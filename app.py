
import os
import re
import uuid
import requests

from datetime import datetime
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

# Load environment variables from the project folder
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

app = Flask(__name__)

# Temporary ticket storage
tickets = []

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")


@app.route("/")
def home():
    return render_template("index.html")


# Create a new ticket
@app.route("/api/tickets", methods=["POST"])
def create_ticket():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "Invalid request data"}), 400

    required_fields = [
        "name", "email", "subject",
        "category", "priority", "description"
    ]

    for field in required_fields:
        if not isinstance(data.get(field), str) or not data[field].strip():
            return jsonify({"error": f"{field} is required"}), 400

    email = data["email"].strip()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({"error": "Enter a valid email address"}), 400

    if data["priority"] not in ["Low", "Medium", "High"]:
        return jsonify({"error": "Invalid priority"}), 400

    if data["category"] not in [
        "Technical Support", "Account Issue",
        "Hardware Issue", "Other"
    ]:
        return jsonify({"error": "Invalid category"}), 400

    ticket = {
        "ticket_id": str(uuid.uuid4())[:8].upper(),
        "name": data["name"].strip(),
        "email": email,
        "subject": data["subject"].strip(),
        "category": data["category"],
        "priority": data["priority"],
        "description": data["description"].strip(),
        "status": "Open",
        "assigned_to": None,
        "ai_response": None,
        "ai_processed": False,
        "created_at": datetime.now().strftime("%d-%m-%Y %I:%M %p")
    }

    tickets.append(ticket)

    return jsonify({
        "message": "Ticket created successfully",
        "ticket": ticket
    }), 201


# Retrieve all tickets
@app.route("/api/tickets", methods=["GET"])
def get_tickets():
    return jsonify({
        "total_tickets": len(tickets),
        "tickets": tickets
    }), 200


# Retrieve unassigned tickets that need AI processing
@app.route("/api/tickets/unassigned", methods=["GET"])
def get_unassigned_tickets():
    unassigned = [
        ticket for ticket in tickets
        if ticket["assigned_to"] is None
        and not ticket["ai_processed"]
    ]

    return jsonify({
        "total_unassigned": len(unassigned),
        "tickets": unassigned
    }), 200


# Retrieve one ticket by ID
@app.route("/api/tickets/<ticket_id>", methods=["GET"])
def get_ticket(ticket_id):
    for ticket in tickets:
        if ticket["ticket_id"] == ticket_id.upper():
            return jsonify(ticket), 200

    return jsonify({"error": "Ticket not found"}), 404


# Save an AI-generated reply to a ticket
def save_ticket_reply(ticket_id, reply):
    for ticket in tickets:
        if ticket["ticket_id"] == ticket_id.upper():
            ticket["ai_response"] = reply
            ticket["ai_processed"] = True
            ticket["status"] = "In Progress"
            ticket["ai_replied_at"] = datetime.now().strftime(
                "%d-%m-%Y %I:%M %p"
            )
            return ticket

    return None


# Ticket reply REST API
@app.route("/api/tickets/<ticket_id>/reply", methods=["POST"])
def post_ticket_reply(ticket_id):
    data = request.get_json(silent=True)

    if not data or not isinstance(data.get("reply"), str):
        return jsonify({"error": "Reply is required"}), 400

    reply = data["reply"].strip()

    if not reply:
        return jsonify({"error": "Reply cannot be empty"}), 400

    ticket = save_ticket_reply(ticket_id, reply)

    if ticket is None:
        return jsonify({"error": "Ticket not found"}), 404

    return jsonify({
        "message": "Reply saved successfully",
        "ticket": ticket
    }), 200


# Generate an AI answer using OpenRouter
def generate_ai_reply(ticket):
    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        raise RuntimeError("OpenRouter API key is missing from .env")

    # Send only the issue details, not the customer's name or email
    ticket_details = f"""
    Subject: {ticket['subject']}
    Category: {ticket['category']}
    Priority: {ticket['priority']}
    Description: {ticket['description']}
    """

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional customer support assistant. "
                    "Understand the customer's issue and provide a clear, "
                    "polite and helpful troubleshooting response. "
                    "Do not invent company policies or claim that actions "
                    "have been completed. Ask for clarification when needed."
                )
            },
            {
                "role": "user",
                "content": ticket_details
            }
        ],
        "temperature": 0.4,
        "max_tokens": 400
    }

    response = requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    result = response.json()
    reply = result["choices"][0]["message"]["content"]

    if not isinstance(reply, str) or not reply.strip():
        raise RuntimeError("The AI returned an empty response")

    return reply.strip()


# AI Help Desk Agent: process unassigned tickets
@app.route("/api/agent/process-unassigned", methods=["POST"])
def process_unassigned_tickets():
    if not os.getenv("OPENROUTER_API_KEY"):
        return jsonify({
            "error": "OpenRouter API key is missing from .env"
        }), 503

    pending_tickets = [
        ticket for ticket in tickets
        if ticket["assigned_to"] is None
        and not ticket["ai_processed"]
    ]

    processed = []
    errors = []

    for ticket in pending_tickets:
        try:
            ai_reply = generate_ai_reply(ticket)

            saved_ticket = save_ticket_reply(
                ticket["ticket_id"],
                ai_reply
            )

            processed.append({
                "ticket_id": saved_ticket["ticket_id"],
                "ai_response": saved_ticket["ai_response"]
            })

        except (requests.RequestException, RuntimeError,
                KeyError, IndexError) as error:
            errors.append({
                "ticket_id": ticket["ticket_id"],
                "error": str(error)
            })

    return jsonify({
        "message": "AI ticket processing completed",
        "total_processed": len(processed),
        "processed_tickets": processed,
        "errors": errors
    }), 200


# Update ticket status
@app.route("/api/tickets/<ticket_id>/status", methods=["PATCH"])
def update_ticket_status(ticket_id):
    data = request.get_json(silent=True)

    if not data or data.get("status") not in [
        "Open", "In Progress", "Resolved"
    ]:
        return jsonify({"error": "Invalid ticket status"}), 400

    for ticket in tickets:
        if ticket["ticket_id"] == ticket_id.upper():
            ticket["status"] = data["status"]

            return jsonify({
                "message": "Ticket status updated",
                "ticket": ticket
            }), 200

    return jsonify({"error": "Ticket not found"}), 404


if __name__ == "__main__":
    app.run(debug=True, port=5000)
