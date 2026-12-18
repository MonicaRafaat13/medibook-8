
<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="java.util.List, java.util.Map" %>

<%
    List<Map<String, Object>> appointments =
        (List<Map<String, Object>>) request.getAttribute("appointments");

    String successMessage =
        (String) request.getAttribute("successMessage");
%>

<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
    <meta charset="UTF-8">
    <title>My Appointments - MediBook</title>

    <style>
        body {
            font-family: Arial, sans-serif;
            background: #f1f5f9;
            margin: 0;
            padding: 30px;
        }

        .container {
            max-width: 1100px;
            margin: auto;
        }

        h1 {
            color: #176b87;
            text-align: center;
        }

        .appointment {
            background: white;
            padding: 25px;
            margin: 20px 0;
            border-radius: 12px;
            box-shadow: 0 4px 15px #ddd;
        }

        .appointment p {
            margin: 12px 0;
            color: #334155;
        }

        .status {
            font-weight: bold;
        }

        .confirmed { color: #15803d; }
        .completed { color: #176b87; }
        .cancelled { color: #dc2626; }

        button {
            background: #dc2626;
            color: white;
            border: none;
            padding: 11px 20px;
            border-radius: 7px;
            cursor: pointer;
        }

        button:hover {
            background: #b91c1c;
        }

        .back {
            display: inline-block;
            margin-top: 20px;
            color: #176b87;
        }

        .empty {
            background: white;
            padding: 30px;
            text-align: center;
            border-radius: 12px;
        }

        .success-message {
            background: #dcfce7;
            color: #166534;
            padding: 14px;
            border-radius: 8px;
            text-align: center;
            margin-bottom: 20px;
            font-weight: bold;
        }
    </style>
</head>

<body>

<div class="container">

    <% if (successMessage != null) { %>
        <p class="success-message">
            <%= successMessage %>
        </p>
    <% } %>

    <h1>My Appointments</h1>

    <% if (appointments == null || appointments.isEmpty()) { %>

        <div class="empty">
            <h3>No appointments found.</h3>
            <p>You have no appointments yet.</p>
        </div>

    <% } else { %>

        <% for (Map<String, Object> appointment : appointments) {

            String status = String.valueOf(appointment.get("status"));

            String statusClass = status.equalsIgnoreCase("CONFIRMED")
                ? "confirmed"
                : status.equalsIgnoreCase("COMPLETED")
                    ? "completed"
                    : status.equalsIgnoreCase("CANCELLED")
                        ? "cancelled"
                        : "";
        %>

        <div class="appointment">

            <h3>
                Appointment #<%= appointment.get("appointment_id") %>
            </h3>

            <p>
                <strong>Doctor:</strong>
                <%= appointment.get("doctor_name") %>
            </p>

            <p>
                <strong>Room:</strong>
                <%= appointment.get("room") %>
            </p>

            <p>
                <strong>Date:</strong>
                <%= appointment.get("slot_date") %>
            </p>

            <p>
                <strong>Time:</strong>
                <%= appointment.get("start_time") %>
            </p>

            <p>
                <strong>Reason:</strong>
                <%= appointment.get("reason") %>
            </p>

            <p>
                <strong>Status:</strong>
                <span class="status <%= statusClass %>">
                    <%= status %>
                </span>
            </p>

            <% if (status.equalsIgnoreCase("CONFIRMED")) { %>

                <form action="<%= request.getContextPath() %>/cancel"
                      method="post"
                      onsubmit="return confirm('Are you sure you want to cancel this appointment?');">

                    <input type="hidden"
                           name="appointment_id"
                           value="<%= appointment.get("appointment_id") %>">

                    <button type="submit">
                        Cancel Appointment
                    </button>
                </form>

            <% } %>

        </div>

        <% } %>

    <% } %>

    <a class="back"
       href="<%= request.getContextPath() %>/doctors">
        Back to Doctors
    </a>

</div>

</body>
</html>
