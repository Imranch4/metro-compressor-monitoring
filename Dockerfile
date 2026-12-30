# Le service de calcul. Les données, les mots de passe et les modèles ne sont pas dans l'image.
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements-service.txt .
RUN pip install --no-cache-dir -r requirements-service.txt
COPY config ./config
COPY src ./src
# Le programme n'a pas besoin des droits d'administrateur.
RUN useradd --no-create-home calcul
USER calcul
EXPOSE 8000
CMD ["uvicorn", "service:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
