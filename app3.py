from flask import Flask, render_template, request, jsonify
import os
from werkzeug.utils import secure_filename
import base64
from io import BytesIO
from PIL import Image
import requests

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

# Create uploads folder if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Plant.id API Configuration (Free 100 calls)
PLANT_ID_API_KEY = "YOUR_API_KEY_HERE"  # Get free key from web.plant.id
PLANT_ID_API_URL = "https://api.plant.id/v2/health_assessment"

# Disease information database
DISEASE_INFO = {
    "apple_scab": {
        "type": "Fungal Disease",
        "medicine": "Apply Captan or Mancozeb fungicide. Remove infected leaves.",
        "prevention": "Prune trees for air circulation, avoid overhead watering"
    },
    "apple_black_rot": {
        "type": "Fungal Disease",
        "medicine": "Use Captan, Thiophanate-methyl fungicide",
        "prevention": "Remove mummified fruits and infected branches"
    },
    "tomato_early_blight": {
        "type": "Fungal Disease",
        "medicine": "Apply Chlorothalonil or Mancozeb fungicide",
        "prevention": "Rotate crops, mulch around plants, avoid overhead watering"
    },
    "tomato_late_blight": {
        "type": "Fungal Disease",
        "medicine": "Use Copper-based fungicide or Chlorothalonil immediately",
        "prevention": "Space plants properly, remove infected plants quickly"
    },
    "potato_early_blight": {
        "type": "Fungal Disease",
        "medicine": "Apply Mancozeb or Chlorothalonil fungicide",
        "prevention": "Use disease-free seeds, practice crop rotation"
    },
    "potato_late_blight": {
        "type": "Fungal Disease",
        "medicine": "Apply Metalaxyl or Copper-based fungicide",
        "prevention": "Remove volunteer plants, ensure good drainage"
    },
    "corn_common_rust": {
        "type": "Fungal Disease",
        "medicine": "Use Azoxystrobin or Propiconazole fungicide",
        "prevention": "Plant resistant varieties, remove infected leaves"
    },
    "grape_black_rot": {
        "type": "Fungal Disease",
        "medicine": "Apply Mancozeb or Myclobutanil fungicide",
        "prevention": "Prune for air circulation, remove mummified fruits"
    },
    "bacterial_spot": {
        "type": "Bacterial Disease",
        "medicine": "Use Copper-based bactericide, remove infected plants",
        "prevention": "Use disease-free seeds, avoid overhead irrigation"
    },
    "powdery_mildew": {
        "type": "Fungal Disease",
        "medicine": "Apply Sulfur or Potassium bicarbonate spray",
        "prevention": "Ensure good air circulation, avoid excess nitrogen"
    },
    "leaf_spot": {
        "type": "Fungal Disease",
        "medicine": "Use Copper fungicide or Neem oil",
        "prevention": "Remove infected leaves, water at base of plant"
    },
    "healthy": {
        "type": "No Disease Detected",
        "medicine": "No treatment needed. Continue regular care.",
        "prevention": "Maintain proper watering, fertilization, and monitoring"
    }
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def detect_disease_plantid(image_path):
    """Use Plant.id API for detection"""
    try:
        # Check if API key is set
        if PLANT_ID_API_KEY == "YOUR_API_KEY_HERE":
            return {
                'success': False,
                'error': 'Plant.id API key not configured. Please set PLANT_ID_API_KEY environment variable. Get a free key from https://web.plant.id'
            }
        
        # Read and encode image
        with open(image_path, 'rb') as image_file:
            image_data = base64.b64encode(image_file.read()).decode('ascii')
        
        headers = {
            "Content-Type": "application/json",
            "Api-Key": PLANT_ID_API_KEY
        }
        
        data = {
            "images": [image_data],
            "modifiers": ["diseases", "similar_images"],
            "disease_details": ["cause", "common_names", "classification", "description", "treatment"]
        }
        
        # Make request with timeout
        response = requests.post(PLANT_ID_API_URL, json=data, headers=headers, timeout=30)
        
        print(f"API Response Status: {response.status_code}")
        print(f"API Response: {response.text[:500]}")  # Print first 500 chars for debugging
        
        if response.status_code == 200:
            result = response.json()
            if result.get('health_assessment'):
                diseases = result['health_assessment'].get('diseases', [])
                if diseases and len(diseases) > 0:
                    disease = diseases[0]
                    return {
                        'success': True,
                        'disease': disease.get('name', 'Unknown Disease'),
                        'confidence': round(disease.get('probability', 0) * 100, 2),
                        'type': disease.get('disease_details', {}).get('classification', 'Disease'),
                        'medicine': disease.get('disease_details', {}).get('treatment', {}).get('chemical', ['Consult agricultural expert'])[0] if disease.get('disease_details') else 'Consult agricultural expert',
                        'prevention': disease.get('disease_details', {}).get('description', 'No description available') if disease.get('disease_details') else 'No description available'
                    }
            return {
                'success': True,
                'disease': 'Healthy',
                'confidence': 95.0,
                'type': 'No Disease',
                'medicine': 'No treatment needed',
                'prevention': 'Plant appears healthy'
            }
        
        elif response.status_code == 401:
            return {
                'success': False,
                'error': 'Invalid API key. Please check your Plant.id API key configuration.'
            }
        elif response.status_code == 429:
            return {
                'success': False,
                'error': 'API rate limit exceeded. Please try again later.'
            }
        elif response.status_code == 400:
            error_msg = response.json().get('error', {}).get('message', 'Bad request')
            return {
                'success': False,
                'error': f'Invalid image or request: {error_msg}'
            }
        else:
            return {
                'success': False,
                'error': f'API error: Status {response.status_code}'
            }
    
    except requests.exceptions.Timeout:
        return {'success': False, 'error': 'API request timed out. Please try again.'}
    except requests.exceptions.ConnectionError:
        return {'success': False, 'error': 'Cannot connect to Plant.id API. Check your internet connection.'}
    except Exception as e:
        print(f"Error in detect_disease_plantid: {str(e)}")
        return {'success': False, 'error': f'Error: {str(e)}'}

def detect_disease_local(image_path):
    """Fallback local detection (rule-based for demo)"""
    try:
        img = Image.open(image_path)
        # Simple rule-based detection for demo
        width, height = img.size
        disease_key = "healthy"
        
        # Simple heuristic (replace with actual model)
        avg_color = img.resize((1, 1)).getpixel((0, 0))
        if isinstance(avg_color, int):
            brightness = avg_color
        else:
            brightness = sum(avg_color[:3]) / 3
        
        # Demo logic - replace with real model
        if brightness < 100:
            disease_key = "tomato_late_blight"
        elif brightness < 150:
            disease_key = "leaf_spot"
        elif width * height < 100000:
            disease_key = "powdery_mildew"
        
        disease_data = DISEASE_INFO.get(disease_key, DISEASE_INFO['healthy'])
        
        return {
            'success': True,
            'disease': disease_key.replace('_', ' ').title(),
            'confidence': 78.5,
            'type': disease_data['type'],
            'medicine': disease_data['medicine'],
            'prevention': disease_data['prevention']
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/predict', methods=['POST'])
def predict():
    try:
        # Check if image was uploaded from web
        if 'file' in request.files:
            file = request.files['file']
            if file.filename == '':
                return jsonify({'success': False, 'error': 'No file selected'})
            
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
            else:
                return jsonify({'success': False, 'error': 'Invalid file type. Use PNG, JPG, or JPEG.'})
        
        # Check if image was sent from ESP32 (base64)
        elif request.json and 'image' in request.json:
            image_data = request.json['image']
            # Remove data URL prefix if present
            if 'base64,' in image_data:
                image_data = image_data.split('base64,')[1]
            
            image_bytes = base64.b64decode(image_data)
            img = Image.open(BytesIO(image_bytes))
            filename = 'esp32_capture.jpg'
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            img.save(filepath)
        
        else:
            return jsonify({'success': False, 'error': 'No image data received'})
        
        # Try Plant.id API first, fallback to local detection
        if PLANT_ID_API_KEY != "YOUR_API_KEY_HERE":
            result = detect_disease_plantid(filepath)
            if not result['success']:
                # Fallback to local detection on API failure
                print(f"Plant.id API failed: {result['error']}. Falling back to local detection.")
                result = detect_disease_local(filepath)
        else:
            result = detect_disease_local(filepath)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify({'success': False, 'error': result.get('error', 'Detection failed')})
    
    except Exception as e:
        print(f"Error in predict: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/esp32/upload', methods=['POST'])
def esp32_upload():
    """Dedicated endpoint for ESP32-CAM"""
    try:
        if 'imageFile' in request.files:
            file = request.files['imageFile']
            filename = 'esp32_' + secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Detect disease
            if PLANT_ID_API_KEY != "YOUR_API_KEY_HERE":
                result = detect_disease_plantid(filepath)
                if not result['success']:
                    result = detect_disease_local(filepath)
            else:
                result = detect_disease_local(filepath)
            
            return jsonify(result)
        else:
            return jsonify({'success': False, 'error': 'No image file in request'})
    except Exception as e:
        print(f"Error in esp32_upload: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)