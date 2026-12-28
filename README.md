# News Search

A Streamlit app that searches dated Markdown files stored in MEGA.

## Requirements

- Python 3.15 or newer
- [uv](https://docs.astral.sh/uv/)
- Docker (optional)
- A MEGA account

## Required environment variables

The app requires both variables to connect to MEGA:

- `MEGA_EMAIL` — MEGA account email address
- `MEGA_PASSWORD` — MEGA account password

Keep these credentials private. Do not commit them to the repository.

## Run locally

Install dependencies:

```sh
uv sync
```

Set `MEGA_EMAIL` and `MEGA_PASSWORD` in your shell, then start Streamlit:

```sh
uv run streamlit run app.py
```

Alternatively, create a local `.env` file containing those two variables and run:

```sh
uv run --env-file .env streamlit run app.py
```

Open the URL printed by Streamlit (usually <http://localhost:8501>).

## Run with Docker

Build the image:

```sh
docker build -t hello-service .
```

Create a local `.env` file with `MEGA_EMAIL` and `MEGA_PASSWORD`, then start the container:

```sh
docker run --rm --env-file .env -p 8501:8501 hello-service
```

Open <http://localhost:8501>. The app listens on `0.0.0.0:8501` inside the container and runs as a non-root user.


## CI requirements
for CI to work, github action secrets must be set for ECR_REPOSITORY and AWS_ROLE_ARN so that the action can push to ECR and assume the role to deploy to ECS.