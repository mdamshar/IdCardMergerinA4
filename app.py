import os
import zipfile
import shutil
from flask import Flask, render_template, request, send_file, after_this_request
from werkzeug.utils import secure_filename
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.units import mm
from PIL import Image

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'uploads')
app.config['OUTPUT_FOLDER'] = os.path.join(os.getcwd(), 'outputs')
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max upload

# Ensure directories exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'zip'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Layout Constants (in mm) for Landscape A4
# Grid: 5 Columns, 2 Rows
# The slots are Vertical (Portrait) on the Landscape page.
# Slot Size: 54mm width x 86mm height.

CARD_WIDTH_DRAW = 54 * mm
CARD_HEIGHT_DRAW = 86 * mm

# Margins to center the grid
# Horizontal: (297 - (5 * 54) - (4 * 3)) / 2 = (297 - 270 - 12) / 2 = 15 / 2 = 7.5mm
# Vertical: (210 - (2 * 86) - (1 * 10)) / 2 = (210 - 172 - 10) / 2 = 28 / 2 = 14mm
MARGIN_LEFT = 7.5 * mm
MARGIN_BOTTOM = 14 * mm
GAP_X = 3 * mm
GAP_Y = 10 * mm

# Target Pixel Dimensions (High quality ~178 DPI matching 54x86mm)
# User requested: 600.6px x 378.5px
TARGET_WIDTH_PX = 601  # rounded from 600.6
TARGET_HEIGHT_PX = 379 # rounded from 378.5

def generate_pdf(image_list, output_path):
    # Setup Canvas in Landscape
    c = canvas.Canvas(output_path, pagesize=landscape(A4))
    
    # Process images in chunks of 10
    images_per_page = 10
    for i in range(0, len(image_list), images_per_page):
        batch = image_list[i:i + images_per_page]
        
        for idx, img_path in enumerate(batch):
            # 5 Cols, 2 Rows
            row = idx // 5 
            col = idx % 5
            
            x = MARGIN_LEFT + (col * (CARD_WIDTH_DRAW + GAP_X))
            
            # Row 0 is Top, Row 1 is Bottom
            if row == 0:
                y = MARGIN_BOTTOM + CARD_HEIGHT_DRAW + GAP_Y
            else:
                y = MARGIN_BOTTOM

            try:
                # Open image
                with Image.open(img_path) as img:
                    # Logic:
                    # 1. Determine orientation.
                    # 2. Resize to strict pixels: (601, 379) if Landscape, (379, 601) if Portrait.
                    # 3. Pass *resized* image to ReportLab.
                    
                    img_w, img_h = img.size
                    
                    # Determine target dimensions based on orientation
                    if img_w > img_h:
                        # Landscape Image
                        target_size = (TARGET_WIDTH_PX, TARGET_HEIGHT_PX) # (601, 379)
                    else:
                        # Portrait/Square Image
                        target_size = (TARGET_HEIGHT_PX, TARGET_WIDTH_PX) # (379, 601)
                    
                    # High quality resize
                    if img.size != target_size:
                        img = img.resize(target_size, Image.Resampling.LANCZOS)
                    
                    # Now img is strictly 601x379 or 379x601
                    
                    c.saveState()
                    c.translate(x + CARD_WIDTH_DRAW / 2, y + CARD_HEIGHT_DRAW / 2)
                    
                    # If image is Landscape (601x379), we rotate 90 deg to fit the Portrait slot (54x86mm).
                    if img.width > img.height:
                        # Rotate 90 deg
                        c.rotate(90)
                        # Draw into rotated box (H_DRAW x W_DRAW) = (86 x 54)
                        # The image is 601 wide, 379 high (pixels).
                        # We map it to 86mm wide, 54mm high (physical).
                        c.drawImage(ImageReader(img), -CARD_HEIGHT_DRAW/2, -CARD_WIDTH_DRAW/2, 
                                  width=CARD_HEIGHT_DRAW, height=CARD_WIDTH_DRAW, 
                                  preserveAspectRatio=False, anchor='c')
                    else:
                        # Already Vertical (379x601)
                        # Map to 54mm wide, 86mm high (physical).
                        c.drawImage(ImageReader(img), -CARD_WIDTH_DRAW/2, -CARD_HEIGHT_DRAW/2, 
                                  width=CARD_WIDTH_DRAW, height=CARD_HEIGHT_DRAW, 
                                  preserveAspectRatio=False, anchor='c')
                        
                    c.restoreState()
                    
                    # Draw border
                    c.setStrokeColorRGB(0.8, 0.8, 0.8)
                    c.rect(x, y, CARD_WIDTH_DRAW, CARD_HEIGHT_DRAW)
                    
            except Exception as e:
                print(f"Error drawing {img_path}: {e}")
                
        c.showPage()
        
    c.save()

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        if 'file' not in request.files:
            return 'No file part', 400
        file = request.files['file']
        if file.filename == '':
            return 'No selected file', 400
            
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            zip_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(zip_path)
            
            extract_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'extracted_' + filename.rsplit('.', 1)[0])
            os.makedirs(extract_dir, exist_ok=True)
            
            try:
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)
            except zipfile.BadZipFile:
                 return 'Invalid Zip File', 400

            # Find all images
            image_files = []
            for root, dirs, files in os.walk(extract_dir):
                for f in files:
                    if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                        image_files.append(os.path.join(root, f))
            
            # Sort images to maintain order
            image_files.sort()
            
            if not image_files:
                return 'No images found in zip', 400
                
            output_filename = f"Merged_IDs_{filename.rsplit('.', 1)[0]}.pdf"
            output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
            
            generate_pdf(image_files, output_path)
            
            # Clean up extracted files (optional - leaving for now or use cleanup script)
            # shutil.rmtree(extract_dir)
            # os.remove(zip_path)
            
            return send_file(output_path, as_attachment=True)
            
    return render_template('index.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
