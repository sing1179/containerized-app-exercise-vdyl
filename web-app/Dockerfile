FROM python:3.13-slim

WORKDIR /app

RUN pip install --no-cache-dir pipenv
COPY Pipfile Pipfile.lock ./
RUN pipenv install --system --deploy
RUN mkdir /app/uploads

COPY . .

EXPOSE 5000
CMD ["python", "app.py"]