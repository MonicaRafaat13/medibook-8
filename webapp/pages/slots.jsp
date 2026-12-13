
<%@ page contentType="text/html;charset=UTF-8" %>
<%@ page import="java.util.*" %>

<%!
    // Convert time into HH:mm format
    private String formatTime(Object value) {
        if (value == null) {
            return "";
        }

        String time = String.valueOf(value);

        try {
            String[] parts = time.split(":");

            int first = (int) Double.parseDouble(parts[0]);

            if (first > 23) {
                int hours = first / 3600;
                int minutes = (first % 3600) / 60;

                return String.format(
                    java.util.Locale.US,
                    "%02d:%02d",
                    hours,
                    minutes
                );
            }

            if (parts.length >= 2) {
                int minutes = (int) Double.parseDouble(parts[1]);

                return String.format(
                    java.util.Locale.US,
                    "%02d:%02d",
                    first,
                    minutes
                );
            }

        } catch (Exception e) {
            return time;
        }

        return time;
    }

    // Convert IDs like 3 or 3.0 into integer values
    private int parseId(Object value) {
        if (value == null) {
            return 0;
        }

        return (int) Double.parseDouble(
            String.valueOf(value).trim()
        );
    }
%>

<%
    // Check patient login
    if (session.getAttribute("patient_id") == null) {
        response.sendRedirect("login.jsp");
        return;
    }

    // Get doctor and slots from SlotServlet
    Map<String, Object> doctor =
        (Map<String, Object>) request.getAttribute("doctor");

    List<Map<String, Object>> slots =
        (List<Map<String, Object>>) request.getAttribute("slots");

    // Get doctor ID from request as fallback
    String requestDoctorId = request.getParameter("doctor_id");
%>

<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>MediBook - Available Slots</title>

    <style>
        body {
            font-family: Arial, sans-serif;
            background: #f1f5f9;
            margin: 0;
            padding: 30px;
        }

        .container {
            max-width: 850px;
            margin: auto;
        }

        .doctor-card, .slot-card {
            background: white;
            padding: 20px;
            margin: 15px 0;
            border-radius: 12px;
            box-shadow: 0 3px 12px #ddd;
        }

        h2 {
            color: #176b87;
        }

        .slot-card {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 15px;
        }

        button {
            background: #176b87;
            color: white;
            border: none;
            padding: 10px 18px;
            border-radius: 7px;
            cursor: pointer;
        }

        button:hover {
            background: #12546b;
        }

        a {
            color: #176b87;
            text-decoration: none;
        }

        .error {
            color: #dc2626;
            font-weight: bold;
        }
    </style>
</head>

<body>

<div class="container">

    <a href="doctors">← Back to Doctors</a>

    <h1>Available Appointments</h1>

    <% if (doctor != null) { %>

        <div class="doctor-card">

            <h2><%= doctor.get("name") %></h2>

            <p>
                Specialty:
                <%= doctor.get("specialty") %>
            </p>

            <p>
                Room:
                <%= doctor.get("room") %>
            </p>

        </div>

    <% } %>

    <h2>Select Your Slot</h2>

    <% if (slots != null && !slots.isEmpty()) {

        for (Map<String, Object> slot : slots) {

            // Read slot ID safely
            int slotId = parseId(slot.get("slot_id"));

            // Read doctor ID, with fallback
            Object doctorIdValue = slot.get("doctor_id");

            int doctorId;

            if (doctorIdValue != null) {
                doctorId = parseId(doctorIdValue);
            } else if (requestDoctorId != null
                    && !requestDoctorId.isBlank()) {
                doctorId = parseId(requestDoctorId);
            } else {
                doctorId = 0;
            }

    %>

        <div class="slot-card">

            <div>

                <p>
                    <strong>Date:</strong>
                    <%= slot.get("slot_date") %>
                </p>

                <p>
                    <strong>Time:</strong>
                    <%= formatTime(slot.get("start_time")) %>
                </p>

            </div>

            <form action="quote" method="post">

                <input
                    type="hidden"
                    name="slot_id"
                    value="<%= slotId %>"
                >

                <input
                    type="hidden"
                    name="doctor_id"
                    value="<%= doctorId %>"
                >

                <button type="submit">
                    Select Slot
                </button>

            </form>

        </div>

    <%
        }
    } else {
    %>

        <p>No available slots for this doctor.</p>

    <% } %>

</div>

</body>
</html>
