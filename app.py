from flask import Flask, request, jsonify, render_template
from groq import Groq
import PyPDF2
import io
import os

app = Flask(__name__)

# Temporary document storage
document_store = {
    "text": "",
    "filename": ""
}
import os
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def extract_text_from_pdf(pdf_file):
    """
    Extract text from uploaded PDF
    """
    try:
        reader = PyPDF2.PdfReader(pdf_file)

        text = ""

        for i, page in enumerate(reader.pages):
            text += f"\n--- Page {i+1} ---\n"

            extracted = page.extract_text()

            if extracted:
                text += extracted

        return text

    except Exception as e:
        raise Exception(f"PDF extraction failed: {str(e)}")


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    try:
        if "file" not in request.files:
            return jsonify({
                "error": "No file uploaded"
            }), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({
                "error": "Please select a PDF file"
            }), 400

        if not file.filename.lower().endswith(".pdf"):
            return jsonify({
                "error": "Only PDF files are allowed"
            }), 400

        pdf_bytes = io.BytesIO(file.read())

        text = extract_text_from_pdf(pdf_bytes)

        if not text.strip():
            return jsonify({
                "error": "No readable text found in PDF"
            }), 400

        document_store["text"] = text
        document_store["filename"] = file.filename

        return jsonify({
            "success": True,
            "filename": file.filename,
            "pages": text.count("--- Page"),
            "preview": text[:300] + ("..." if len(text) > 300 else "")
        })

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500


@app.route("/ask", methods=["POST"])
def ask():
    try:
        data = request.get_json()

        question = data.get("question", "").strip()

        if not document_store["text"]:
            return jsonify({
                "error": "Please upload a document first"
            }), 400

        if not question:
            return jsonify({
                "error": "Please enter a question"
            }), 400

        prompt = f"""
You are an AI Legal and Tax Research Assistant.

You help users understand legal, tax, compliance, audit, and regulatory documents.

DOCUMENT NAME:
{document_store["filename"]}

DOCUMENT CONTENT:
{document_store["text"][:12000]}

USER QUESTION:
{question}

Instructions:
- Answer ONLY from the document
- Cite relevant page references whenever possible
- If information is unavailable, clearly say so
- Explain in simple language
- Highlight risks using ⚠️
- End with a short summary

Answer:
"""

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_tokens=1000
        )

        answer = response.choices[0].message.content

        return jsonify({
            "answer": answer
        })

    except Exception as e:
        return jsonify({
            "error": f"AI request failed: {str(e)}"
        }), 500


@app.route("/checklist", methods=["POST"])
def checklist():
    try:
        if not document_store["text"]:
            return jsonify({
                "error": "Please upload a document first"
            }), 400

        prompt = f"""
You are a legal compliance expert.

Based ONLY on the document below, generate a practical compliance checklist.

DOCUMENT:
{document_store["filename"]}

CONTENT:
{document_store["text"][:10000]}

Generate exactly in this format:

## Compliance Checklist for: {document_store["filename"]}

### 🔴 High Priority (Do Immediately)
- [ ] Item

### 🟡 Medium Priority (Do This Week)
- [ ] Item

### 🟢 Low Priority (Do This Month)
- [ ] Item

### ⚠️ Risk Flags
- Risk

Maximum 15 checklist items.
Keep recommendations specific to the document.
"""

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_tokens=1000
        )

        checklist_result = response.choices[0].message.content

        return jsonify({
            "checklist": checklist_result
        })

    except Exception as e:
        return jsonify({
            "error": f"Checklist generation failed: {str(e)}"
        }), 500


@app.route("/health")
def health():
    return jsonify({
        "status": "running",
        "document_loaded": bool(document_store["text"]),
        "filename": document_store["filename"]
    })


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )