FROM conda/miniconda3:latest

WORKDIR /app

COPY environment.yml /app/

RUN conda env create -f environment.yml

SHELL ["conda", "run", "-n", "lifeai", "/bin/bash", "-c"]

COPY . /app

EXPOSE 8000

CMD ["conda", "run", "-n", "lifeai", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

