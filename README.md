# readyFreddie
A small utility for seeing new fencers per event based on askFred pages

The script can be run standalone, or deployed as a flask app. A live page is
available at https://readyfreddie.pythonanywhere.com/

To deploy locally, install requirements.txt
`pip install -r requirements.txt`
and launch as a flask server
`python3 -m flask --app flask_app.py run`

or call manually with a tournament url, to run entirely on the commandline

`./readyFreddie.py "https://www.askfred.net/tournaments/f30fa2c5-be04-4f92-9a95-c91c59dd5e2a/preregistrations/"`