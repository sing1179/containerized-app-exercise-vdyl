![Lint](https://github.com/sing1179/containerized-app-exercise-vdyl/actions/workflows/lint.yml/badge.svg)
![Web app](https://github.com/sing1179/containerized-app-exercise-vdyl/actions/workflows/web-app.yml/badge.svg)
![ML client](https://github.com/sing1179/containerized-app-exercise-vdyl/actions/workflows/ml-client.yml/badge.svg)

# Rate My Desk

Take a photo of your desk and find out how messy it really is. The machine learning client spots the objects on your desk, measures how much of the desk is still clear, and turns that into a messiness score from 0 to 100 and a tier, from **Monk** to **Crime Scene**.

The web app lets you sign up, upload a photo, see your result, track your score over the semester, and compare desks on the leaderboard.

## Team

- [Veer Pratap Singh](https://github.com/sing1179)
- [Yusef Moustafa](https://github.com/YusefMoustafa)
- [Denise Koswara](https://github.com/denisekos)
- [Levi Gilbert-Adler](https://github.com/9021007)
- [Monica Lee](https://github.com/monica9482)

## How it works

The system runs as three Docker containers:

- **mongodb** - the database, run from the official `mongo` image
- **web-app** - a Flask app in [`web-app/`](./web-app) where users log in, upload photos and see their results, history and the leaderboard
- **machine-learning-client** - a Python worker in [`machine-learning-client/`](./machine-learning-client) that analyzes new photos and saves their scores

The web app saves each uploaded photo as a scan with `status: "pending"`. The machine learning client checks for pending scans every few seconds, analyzes each one, writes the results back with `status: "done"`, and the web app shows them. If a photo can't be read, its scan is marked `status: "error"` instead.

### Scoring

For each photo, the machine learning client:

1. **Detects objects** with a pretrained [YOLOv8s](https://docs.ultralytics.com/) model, which recognizes everyday items like cups, bottles, books, phones and scissors.
2. **Measures negative space** by splitting the photo into a 16 x 16 grid and checking which cells are covered by objects or edges. More clear desk means less mess.
3. **Combines the two into a score.** Object clutter counts for 60% and covered desk space for 40%. Food and dishes count more than books or phones.

| Tier | Score |
| --- | --- |
| Monk | 0-15 |
| Tidy | 16-35 |
| Lived-in | 36-60 |
| Chaos | 61-80 |
| Crime Scene | 81-100 |

Photos taken in good light give the most accurate results.

## Configuration

The app reads its settings from a `.env` file in the project root. Copy the example and edit it:

```bash
cp env.example .env
```

On Windows, use `copy env.example .env`.

| Variable | What it does |
| --- | --- |
| `MONGO_URI` | MongoDB connection string. Use `mongodb://mongodb:27017` with Docker, or `mongodb://localhost:27017` when running a subsystem directly. |
| `MONGO_DBNAME` | Database name. Defaults to `rate_my_desk`. |
| `SECRET_KEY` | Key Flask uses to sign login sessions. Set it to any long random string. |

The machine learning client also reads these optional settings, which have sensible defaults:

| Variable | Default | What it does |
| --- | --- | --- |
| `POLL_INTERVAL` | `2` | Seconds to wait between checks when no scans are pending |
| `CONFIDENCE_THRESHOLD` | `0.4` | How confident the model must be before an object counts |
| `MODEL_PATH` | `yolov8s.pt` | Which YOLO model weights to use |

No starter data is needed. Users and scans are created as you use the app.

## Running with Docker Compose

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running.

```bash
docker compose up --build
```

This starts MongoDB, the web app and the machine learning client. The first build takes 10-15 minutes because it downloads PyTorch and the model weights. Later builds reuse Docker's cache and start in seconds. Open [http://localhost:8080](http://localhost:8080).

To try it out:

1. Register an account and log in.
2. Go to the capture page and take or upload a photo of your desk.
3. Wait on the result page for your score and tier. It updates on its own once the photo is analyzed.
4. See all your scores and a chart on your history page, and compare with others on the leaderboard.

To stop everything, press `Ctrl+C` and run:

```bash
docker compose down
```

To also delete all saved users and scans, run `docker compose down -v`.

If port 27017 is already in use, stop any other MongoDB container first with `docker stop mongodb`.

## Running each part for development

You need Python 3.13 and [pipenv](https://pipenv.pypa.io/). Start MongoDB first. The first time, run:

```bash
docker run --name mongodb -d -p 27017:27017 mongo
```

After that, use `docker start mongodb`.

### Web app

In your `.env`, set `MONGO_URI=mongodb://localhost:27017`. Then run:

```bash
cd web-app
pipenv install --dev
pipenv run python app.py
```

The app runs on [http://localhost:5000](http://localhost:5000). On macOS, AirPlay can hold port 5000; if you see "Address already in use", run `PORT=5001 pipenv run python app.py` instead.

### Machine learning client

```bash
cd machine-learning-client
pipenv install --dev
pipenv run python worker.py
```

The worker connects to `mongodb://localhost:27017` by default and logs each scan it finishes. Press `Ctrl+C` to stop it. The first scan can take up to a minute while PyTorch loads.

To analyze a single photo without the database:

```bash
pipenv run python -c "import detector; print(detector.analyze_desk(open('desk.jpg', 'rb').read()))"
```

## Tests and linting

Each subsystem has its own tests. From `web-app/` or `machine-learning-client/`:

```bash
pipenv run python -m pytest --cov=. --cov-fail-under=80
pipenv run pylint --recursive=y .
pipenv run black --check .
```

The machine learning client's tests mock the YOLO model and use an in-memory database, so they run in seconds without downloading any weights.