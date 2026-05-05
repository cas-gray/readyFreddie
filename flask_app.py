
# A very simple Flask Hello World app for you to get started with...

import flask
import readyFreddie

app = flask.Flask(__name__)

@app.route('/')
def hello_world():

    err = None
    if "askfred_url" in flask.request.args:
        url = flask.request.args["askfred_url"]

        try:
            html = readyFreddie.fetch_html(url)
            events = readyFreddie.parse_html_tables(html)
            readyFreddie_json = readyFreddie.get_ready_freddie_json(events)
            tournamentName = readyFreddie.get_tournament_name(html)
        except (ValueError, ConnectionError) as e:
            readyFreddie_json = ""
            tournamentName = ""
            err={
                "type": type(e).__name__,
                "text": e.args[0],
            }
    else:
        readyFreddie_json = ""
        tournamentName = ""
    return flask.render_template(
        "index.html",
        name=tournamentName,
        err=err,
        res=readyFreddie_json)

@app.route('/license')
def license():
    with open("LICENSE", 'r') as f:
        license = f.read()
    return flask.Response(license, mimetype='text/plain')