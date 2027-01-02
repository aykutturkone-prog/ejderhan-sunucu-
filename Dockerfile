FROM python:3.12-slim
WORKDIR /app
# Oyun dosyaları
COPY server.py guvenlik_kalkan.py sim.py yedek.py kervan.py guncelleme.py botlar.py botai.py ./
# Oyuncu verileri ayrı klasörde (oyun güncellemelerinden etkilenmez)
ENV PYTHONUNBUFFERED=1 DATA_DIR=/app/veri PORT=8000
RUN mkdir -p /app/veri
EXPOSE 8000
CMD ["python", "server.py"]
