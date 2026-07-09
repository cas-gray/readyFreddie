#! /usr/bin/env python3

####
# MIT License
####

"""readyFreddie is a python script that checks tournament info on askFred,
and tells armory how many fencers to expect to check in at a given time."""

import argparse
import requests_cache
import dataclasses
import collections

import re
import os

from lxml import html

ASKFRED_MATCHER = re.compile(r"https?://www\.askfred\.net/tournaments/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}(/|/preregistrations(/|/0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})?)?")

@dataclasses.dataclass
class Event():
    name: str
    time: str
    fencers: list[str]

def main():
    parser = argparse.ArgumentParser("readyFreddie.")

    parser.add_argument("url", help="The AskFred Registration page")
    parser.add_argument("--output_format", choices=["text", "json"], default="text")

    args = parser.parse_args()

    html_tree = fetch_html(args.url)
    events = parse_html_tables(html_tree)
    print(f"readyFreddie Results for {get_tournament_name(html_tree)}")
    print(get_ready_freddie_text(events))

def fetch_html(url: str) -> html.etree:
    """Fetch the askFred page.

    Args:
        url: The URL of the preregistrations page.

    Raises:
        ConnectionError: Failed to fetch the askFred page
        ValueError: Not a valid askfred url

    Returns:
        The HTML tree
    """
    if not ASKFRED_MATCHER.match(url):
        raise ValueError(f"Bad URL: {url} is not a valid askFred URL")

    # if the URL doesn't end in 'preregistration' assume the user forgot and try to add it
    if not ("/preregistrations") in url:
        url = os.path.join(url, "preregistrations")

    # Headers, cause otherwise Fred complains
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }

    # Fetch the event off askFred
    session = requests_cache.CachedSession(
        'readyFreddie.cache',
        allowable_codes=[200, 400],
        expire_after=3600)

    response = session.get(url, headers=headers)

    if response.status_code == 200:
        html_content = response.text
        return html.fromstring(html_content)
    else:
        raise ConnectionError(f"Failed to fetch tournament page: Error {response.status_code}")

def parse_html_tables(html_tree: html.etree) -> list[Event]:
    """Parse the fetched HTML to extract the events.

    Args:
        html_tree: The extracted HTML from askFred

    Returns:
        The List of extracted events.
    """

    divs = html_tree.xpath("//div[contains(@class, 'card mb-4')]")

    events = []
    for event_div in divs:
        # check if the registrations are on another page
        possible_link_elem = event_div[1][1][0]
        possible_link_url = possible_link_elem.get("href")
        if possible_link_url != None:
            # resolve url
            alt_page_url = "https://www.askfred.net" + possible_link_url
            alt_page_html = fetch_html(alt_page_url)
            events.extend(parse_html_tables(alt_page_html))
        else:
            event = _parse_event_div(event_div)
            events.append(event)
    return events


def _parse_event_div(event_div: html.etree) -> Event:
    """Parse out the html table for a specific event.

    Args:
        event_div: the html table for the event

    Returns:
        the event info"""
    # Strip out the event name
    event_name_elem = event_div[0][0]
    # Capture spurious span
    if len(event_name_elem) > 0:
        event_name_elem = event_div[0][0][0]

    event_name = event_name_elem.text_content()

    # Strip out the event time

    event_time_elem = event_div[0][1]
    # Capture spurious span
    if len(event_time_elem) > 0:
        event_time_elem = event_div[0][1][0]
    event_time_str = str(html.tostring(event_time_elem))
    event_time_str = event_time_str.rsplit(">")[-1]
    event_time = event_time_str.replace('\\n', "").replace("'","").strip().rstrip()
    if event_time == "":
        event_time = "Unknown Start Time"

    # Find the table of fencers
    table_elem = event_div[1][1][1]
    event_fencers = []
    if len(table_elem) == 1:
        if table_elem[0][0].text_content() == "No Registrations":
            return Event(
                event_name,
                event_time,
                fencers=[]
            )
    for row_elem in table_elem:
        fencer_name = row_elem[1].text_content()
        fencer_club  = row_elem[2].text_content().strip()
        if fencer_club == "":
            fencer_club == "Unaffiliated/Unknown"
        event_fencers.append(f"{fencer_name} ({fencer_club})")

    return Event(
                event_name,
                event_time,
                event_fencers
            )


def get_ready_freddie_text(events: list[Event]) -> str:
    """Print the events as a neat table:

    Args:
        events: The events of the tournament (chronologically ordered).

    Returns:
        A printable string version of the readyFreddie results for the tournament
    """
    json = get_ready_freddie_json(events)

    ret_str = ""

    for time in json:
        ret_str += (f"{time}: {json[time]['new_fencers']} new fencers\n")
        for event in json[time]["events"]:
            event_json = json[time]["events"][event]
            ret_str += (f"\tNew fencers for {event}: {event_json["new_fencers"]} ({event_json["prev_inspected_fencers"]} already inspected)\n")

    return ret_str


def get_tournament_name(html_tree: html.etree) -> str:
    """Parse the fetched HTML to extract the tournament name.

    Args:
        html_tree: The extracted HTML from askFred

    Returns:
        The name of the tournament.
    """
    divs = html_tree.xpath("//h1")

    return divs[0].text_content().strip().rstrip()



def get_ready_freddie_json(events: list[Event]) -> dict:
    """Get the readyFreddie results as a JSON dict.

    Args:
        events: The events of the tournament (chronologically ordered).

    Returns:
        The readyFreddie results for the tournament
    """
    seen_fencers = []
    current_time = ""
    current_events = {}

    json_out = collections.OrderedDict()

    for event in events:
        new_fencers = []
        if current_time != event.time:
            # print the previous time
            if current_time != "":
                json_out[current_time] = {}
                json_out[current_time]["events"] = current_events
                json_out[current_time]["new_fencers"] = sum(e["new_fencers"] for e in current_events.values())
                json_out[current_time]["prev_inspected_fencers"] = sum(e["prev_inspected_fencers"] for e in current_events.values())

            current_time = event.time
            current_events = {}

        new_fencers = []
        for fencer in event.fencers:
            if fencer not in seen_fencers:
                new_fencers.append(fencer)
                seen_fencers.append(fencer)
        num_seen = len(event.fencers) - len(new_fencers)
        current_events.update({event.name: {"new_fencers": len(new_fencers), "prev_inspected_fencers": num_seen}})

    # handle the final time slot
    json_out[current_time] = {}
    json_out[current_time]["events"] = current_events
    json_out[current_time]["new_fencers"] = sum(e["new_fencers"] for e in current_events.values())
    json_out[current_time]["prev_inspected_fencers"] = sum(e["prev_inspected_fencers"] for e in current_events.values())


    return json_out

if __name__ == "__main__":
    main()
