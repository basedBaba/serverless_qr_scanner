from flask import Flask, render_template, request
import boto3
import qrcode
import io
import os
import time
import uuid

app = Flask(__name__)

# Initialize AWS clients
# Note: Ensure you have AWS credentials configured or use environment variables
s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Configuration
BUCKET_NAME = os.environ.get('BUCKET_NAME', 'qr-code-bucket')
TABLE_NAME = os.environ.get('TABLE_NAME', 'qr-code-metadata')

@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

@app.route('/generate', methods=['POST'])
def generate():
    text = request.form.get('text')
    
    if not text:
        return render_template('index.html', error="Please enter some text")

    try:
        # 1. Generate QR Code
        img = qrcode.make(text)
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format='PNG')
        img_byte_arr.seek(0)
        
        # Generate a unique ID for the file
        qr_id = str(uuid.uuid4())
        file_name = f"{qr_id}.png"

        # 2. Upload to S3
        s3.put_object(
            Bucket=BUCKET_NAME,
            Key=file_name,
            Body=img_byte_arr,
            ContentType='image/png',
            ACL='public-read' # Required for the S3 URL to be publicly accessible
        )
        
        # Construct S3 URL
        region = s3.meta.region_name
        if not region:
             region = 'us-east-1' # Fallback
        s3_url = f"https://{BUCKET_NAME}.s3.{region}.amazonaws.com/{file_name}"

        # 3. Store Metadata in DynamoDB
        table = dynamodb.Table(TABLE_NAME)
        timestamp = int(time.time())
        table.put_item(
            Item={
                'id': qr_id,
                'text': text,
                's3_url': s3_url,
                'created_at': timestamp
            }
        )

        # Metadata to display
        metadata = {
            'id': qr_id,
            'text': text,
            'created_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(int(time.time())))
        }

        return render_template('index.html', qr_url=s3_url, metadata=metadata)

    except Exception as e:
        return render_template('index.html', error=str(e))

# Lambda Handler for Manual Deployment
try:
    from apig_wsgi import make_lambda_handler
    lambda_handler = make_lambda_handler(app)
except ImportError:
    pass # Fallback for local testing if apig-wsgi is not installed

if __name__ == '__main__':
    app.run(debug=True)
