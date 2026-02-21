FROM python:3.11-slim

RUN pip install --no-cache-dir \
    mlflow==2.16.* \
    psycopg2-binary \
    boto3

EXPOSE 5001

COPY docker/mlflow/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
