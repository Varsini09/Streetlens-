import google.generativeai as genai
import os
import json

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

def classify_issue(image_path):
    model = genai.GenerativeModel("gemini-1.5-flash")

    uploaded_file = genai.upload_file(image_path)

    prompt = """
    Look at this image of a public infrastructure issue.
    Classify it into exactly one of: pothole, garbage, drainage, streetlight, other.
    Also give a confidence score between 0 and 1.
    Respond ONLY in this exact JSON format, nothing else:
    {"issue_type": "pothole", "confidence_score": 0.92}
    """

    response = model.generate_content([uploaded_file, prompt])

    # Clean up response in case Gemini adds markdown formatting
    text = response.text.strip()
    text = text.replace("```json", "").replace("```", "").strip()

    result = json.loads(text)
    return result["issue_type"], result["confidence_score"]