FROM python:3.10-slim

WORKDIR /app

# Install system dependencies required for OpenCV, PyMuPDF, EasyOCR
RUN apt-get update && apt-get install -y \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgl1-mesa-glx \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Pre-download and cache EasyOCR models (English + Hindi for multilingual KYC support)
RUN python -c "import easyocr; reader = easyocr.Reader(['en', 'hi'])"

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
