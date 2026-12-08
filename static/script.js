
const ticketForm = document.getElementById("ticketForm");
const message = document.getElementById("message");
const ticketList = document.getElementById("ticketList");
const submitButton = document.getElementById("submitButton");

const processAiButton = document.getElementById("processAiButton");
const agentMessage = document.getElementById("agentMessage");

let allTickets = [];


// Display messages
function showMessage(element, text, color = "#334155") {
    element.textContent = text;
    element.style.color = color;
}


// Submit a new support ticket
ticketForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const ticketData = {
        name: document.getElementById("name").value.trim(),
        email: document.getElementById("email").value.trim(),
        subject: document.getElementById("subject").value.trim(),
        category: document.getElementById("category").value,
        priority: document.getElementById("priority").value,
        description: document.getElementById("description").value.trim()
    };

    if (Object.values(ticketData).some(value => !value)) {
        showMessage(message, "Please fill in all fields.", "red");
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Submitting...";

    try {
        const response = await fetch("/api/tickets", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(ticketData)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Unable to submit ticket");
        }

        showMessage(
            message,
            `Ticket created successfully! Your ID is ${result.ticket.ticket_id}`,
            "green"
        );

        ticketForm.reset();
        await loadTickets();

    } catch (error) {
        showMessage(message, error.message, "red");
    } finally {
        submitButton.disabled = false;
        submitButton.innerHTML = 'Submit Ticket <span>→</span>';
    }
});


// Load tickets from Flask
async function loadTickets() {
    try {
        const response = await fetch("/api/tickets");

        if (!response.ok) {
            throw new Error("Could not load tickets");
        }

        const result = await response.json();

        allTickets = result.tickets;

        updateDashboard();
        displayTickets(allTickets);

    } catch (error) {
        ticketList.textContent = "Unable to load tickets. Please refresh.";
    }
}


// Update dashboard counts
function updateDashboard() {
    document.getElementById("totalTickets").textContent =
        allTickets.length;

    document.getElementById("openTickets").textContent =
        allTickets.filter(ticket => ticket.status === "Open").length;

    document.getElementById("progressTickets").textContent =
        allTickets.filter(ticket => ticket.status === "In Progress").length;

    document.getElementById("resolvedTickets").textContent =
        allTickets.filter(ticket => ticket.status === "Resolved").length;
}


// Display tickets and AI responses
function displayTickets(tickets) {
    ticketList.replaceChildren();

    if (tickets.length === 0) {
        const empty = document.createElement("div");
        empty.className = "empty-state";

        const heading = document.createElement("h3");
        heading.textContent = "No tickets found";

        const description = document.createElement("p");
        description.textContent = "Submit a ticket to see it here.";

        empty.append(heading, description);
        ticketList.appendChild(empty);
        return;
    }

    tickets.slice().reverse().forEach(ticket => {
        const card = document.createElement("div");
        card.className = "ticket-card";

        const top = document.createElement("div");
        top.className = "ticket-top";

        const id = document.createElement("span");
        id.className = "ticket-id";
        id.textContent = "#" + ticket.ticket_id;

        const status = document.createElement("span");
        status.className = "status";

        const statusClasses = {
            "Open": "status-open",
            "In Progress": "status-progress",
            "Resolved": "status-resolved"
        };

        status.classList.add(statusClasses[ticket.status] || "status-open");
        status.textContent = ticket.status;

        top.append(id, status);

        const subject = document.createElement("h3");
        subject.textContent = ticket.subject;

        const meta = document.createElement("div");
        meta.className = "ticket-meta";

        const category = document.createElement("span");
        category.textContent = ticket.category;

        const priority = document.createElement("span");
        priority.className = "priority";

        const priorityClasses = {
            "High": "priority-high",
            "Medium": "priority-medium",
            "Low": "priority-low"
        };

        priority.classList.add(
            priorityClasses[ticket.priority] || "priority-low"
        );

        priority.textContent = ticket.priority + " Priority";
        meta.append(category, priority);

        const date = document.createElement("p");
        date.className = "ticket-date";
        date.textContent = "Created: " +
            (ticket.created_at || "Date unavailable");

        card.append(top, subject, meta, date);

        // Show AI-generated response when available
        if (ticket.ai_response) {
            const aiBox = document.createElement("div");
            aiBox.className = "ai-response";

            const aiHeading = document.createElement("h4");
            aiHeading.textContent = "AI Support Response";

            const aiText = document.createElement("p");
            aiText.textContent = ticket.ai_response;

            aiBox.append(aiHeading, aiText);
            card.appendChild(aiBox);
        }

        ticketList.appendChild(card);
    });
}


// Process unassigned tickets using the AI agent
processAiButton.addEventListener("click", async function() {
    processAiButton.disabled = true;
    processAiButton.textContent = "Processing Tickets...";

    showMessage(
        agentMessage,
        "AI agent is processing unassigned tickets. Please wait..."
    );

    try {
        const response = await fetch("/api/agent/process-unassigned", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({})
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "AI processing failed");
        }

        let resultMessage =
            `AI processing completed. Successfully processed: ${result.total_processed}`;

        if (result.errors && result.errors.length > 0) {
            resultMessage +=
                `. Errors: ${result.errors.length}. Check the terminal or browser response for details.`;
        }

        showMessage(
            agentMessage,
            resultMessage,
            result.errors?.length ? "#b45309" : "green"
        );

        await loadTickets();

    } catch (error) {
        showMessage(agentMessage, error.message, "red");
    } finally {
        processAiButton.disabled = false;
        processAiButton.textContent = "Process Tickets with AI";
    }
});


// Search tickets
document.getElementById("searchTicket").addEventListener(
    "input",
    function() {
        const searchText = this.value.toLowerCase().trim();

        const filteredTickets = allTickets.filter(ticket =>
            ticket.ticket_id.toLowerCase().includes(searchText) ||
            ticket.subject.toLowerCase().includes(searchText)
        );

        displayTickets(filteredTickets);
    }
);


// Refresh tickets
document.getElementById("refreshButton").addEventListener(
    "click",
    loadTickets
);


// Load tickets when page opens
loadTickets();
