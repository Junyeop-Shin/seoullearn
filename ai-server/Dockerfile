# AI 서버(FastAPI) 이미지. 임베딩 모델은 이미지에 넣지 않고 처음 쓸 때 /hf-cache(docker compose의 볼륨)에 받는다.
# PROJECT_ROOT=/project: data, forms, prompts 같은 저장소 폴더는 docker compose가 /project 아래에 연결한다.
FROM python:3.12-slim

WORKDIR /project/ai-server
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PROJECT_ROOT=/project \
    HF_HOME=/hf-cache

COPY requirements.txt .
# CPU 전용 torch를 먼저 깔아 이미지 크기를 줄인다
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
