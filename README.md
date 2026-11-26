# 4-digit repeat counter

Upload images of 4-digit numbers -> OCR reads them -> you review -> repeats are counted across all images.

## Setup (once)
1. Install Tesseract OCR
   - Windows: https://github.com/UB-Mannheim/tesseract/wiki  (add it to PATH)
   - Ubuntu/EC2: `sudo apt install tesseract-ocr`
   - macOS: `brew install tesseract`
2. `pip install -r requirements.txt`

## Run
    python app.py
Open http://localhost:5000, select all 36 images, check any cards marked "check", press "Count repeats".

On Windows if Tesseract isn't found, add this near the top of app.py:
    pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
