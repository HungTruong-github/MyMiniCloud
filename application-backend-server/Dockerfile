FROM python:3.11-alpine
WORKDIR /app
COPY app.py .
COPY students.json .
COPY templates/ templates/
RUN pip install --no-cache-dir flask requests python-jose pymysql prometheus-flask-exporter
EXPOSE 8081
CMD ["python", "app.py"]