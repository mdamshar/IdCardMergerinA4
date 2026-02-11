# ID Card Merger Flask App

A Flask web application to merge ID card images from a ZIP file into an A4 PDF, arranged 10 per page.

## Setup

1.  **Install Python**: Ensure Python 3.x is installed.
2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

## Usage

1.  **Run the Flask App**:
    ```bash
    python app.py
    ```
2.  **Open Browser**:
    Go to `http://127.0.0.1:5000`.
3.  **Upload ZIP**:
    Select a ZIP file containing your ID card images (JPG, PNG).
4.  **Download PDF**:
    The merged PDF will be generated and downloaded automatically.

## Layout Configuration
The layout is configured for **Landscape A4** paper (297x210mm).
It arranges cards in a **5 columns x 2 rows** grid.
-   **Card Size**: Standard ID-1 (85.6mm x 53.98mm).
-   **Resolution**: Source images are **resized to exactly 601x379 pixels** (approx 178 DPI) before being placed on the PDF to ensure uniform quality and dimensions.
-   **Scaling**: Images fill the slot completely. Aspect ratio is not preserved; images are stretched to the 601x379 target if they differ.
-   **Rotation**: Landscape images are automatically rotated 90 degrees to fit the vertical slots within the grid.
-   You can adjust margins and spacing in `app.py` variables: `MARGIN_LEFT`, `MARGIN_BOTTOM`, `GAP_X`, `GAP_Y`.
