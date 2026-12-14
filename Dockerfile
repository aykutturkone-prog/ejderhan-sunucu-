FROM python:3.12-slim
WORKDIR /app
# Oyun dosyaları
COPY server.py sim.py yedek.py kervan.py guncelleme.py botlar.py botai.py ./
# Oyuncu verileri ayrı klasörde (oyun güncellemelerinden etkilenmez)
ENV PYTHONUNBUFFERED=1 DATA_DIR=/app/veri
RUN mkdir -p /app/veri
VOLUME ["/app/veri"]
CMD ["python", "server.py"]
