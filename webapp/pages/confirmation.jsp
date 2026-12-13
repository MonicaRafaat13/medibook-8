<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.google.gson.*" %>
<%@ page import="java.util.Locale" %>

<%
    if (session.getAttribute("patient_id") == null) {
        response.sendRedirect("login.jsp");
        return;
    }

    JsonObject appointment =
        (JsonObject) request.getAttribute("appointment");

    if (appointment == null) {
        response.sendRedirect("doctors");
        return;
    }

    String appointmentId = appointment.has("appointment_id")
        ? appointment.get("appointment_id").getAsString() : "N/A";

    String status = appointment.has("status")
        ? appointment.get("status").getAsString() : "N/A";

    String doctorName = "N/A";
    String room = "N/A";
    String date = "N/A";
    String time = "N/A";

    if (appointment.has("doctor") && appointment.get("doctor").isJsonObject()) {
        JsonObject doctor = appointment.getAsJsonObject("doctor");

        if (doctor.has("name"))
            doctorName = doctor.get("name").getAsString();

        if (doctor.has("room"))
            room = doctor.get("room").getAsString();
    }

    if (appointment.has("slot") && appointment.get("slot").isJsonObject()) {
        JsonObject slot = appointment.getAsJsonObject("slot");

        if (slot.has("slot_date"))
            date = slot.get("slot_date").getAsString();

        if (slot.has("start_time"))
            time = slot.get("start_time").getAsString();
    }

    String total = "N/A";

    if (appointment.has("invoice") && appointment.get("invoice").isJsonObject()) {
        JsonObject invoice = appointment.getAsJsonObject("invoice");

        if (invoice.has("total")) {
            try {
                total = String.format(
                    Locale.US,
                    "%.2f EGP",
                    invoice.get("total").getAsDouble()
                );
            } catch (Exception e) {
                total = invoice.get("total").getAsString();
            }
        }
    }

    String notification = "N/A";

    if (appointment.has("notification")) {
        notification = appointment.get("notification").getAsString().replace("\"", "");
    }
%>

<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
    <meta charset="UTF-8">
    <title>Booking Confirmation - MediBook</title>

    <style>
        body {
            font-family: Arial, sans-serif;
            background: #f4f6f9;
            padding: 40px 20px;
        }

        .confirmation {
            background: white;
            max-width: 550px;
            margin: auto;
            padding: 30px;
            border-radius: 12px;
            box-shadow: 0 2px 10px #ddd;
        }

        h2 {
            color: #249b62;
            text-align: center;
        }

        p {
            padding: 8px;
            border-bottom: 1px solid #eee;
        }

        a {
            display: inline-block;
            margin-top: 20px;
            background: #2878c7;
            color: white;
            padding: 12px 20px;
            text-decoration: none;
            border-radius: 6px;
        }

        .center {
            text-align: center;
        }
    </style>
</head>

<body>

<div class="confirmation">

    <h2>Booking Confirmed!</h2>

    <p>Appointment Number: <strong><%= appointmentId %></strong></p>
    <p>Doctor: <%= doctorName %></p>
    <p>Room: <%= room %></p>
    <p>Date: <%= date %></p>
    <p>Time: <%= time %></p>
    <p>Status: <%= status %></p>
    <p>Total to Pay: <strong><%= total %></strong></p>
    <p>Notification Status: <%= notification %></p>

    <div class="center">
        <a href="my-appointments">My Appointments</a>
    </div>

</div>

</body>
</html>
