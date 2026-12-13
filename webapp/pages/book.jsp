
<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="java.util.Map" %>
<%@ page import="java.util.Locale" %>

<%
    if (session.getAttribute("patient_id") == null) {
        response.sendRedirect("login.jsp");
        return;
    }

    Map<String, Object> quote =
        (Map<String, Object>) request.getAttribute("quote");

    String doctorId = (String) request.getAttribute("doctorId");
    String slotId = (String) request.getAttribute("slotId");

    if (quote == null || doctorId == null || slotId == null) {
        response.sendRedirect("doctors");
        return;
    }

    double bookingFee = quote.get("booking_fee") instanceof Number
        ? ((Number) quote.get("booking_fee")).doubleValue() : 0;

    double consultationFee = quote.get("consultation_fee") instanceof Number
        ? ((Number) quote.get("consultation_fee")).doubleValue() : 0;

    double insuranceCovered = quote.get("insurance_covered") instanceof Number
        ? ((Number) quote.get("insurance_covered")).doubleValue() : 0;

    double loyaltyDiscount = quote.get("loyalty_discount") instanceof Number
        ? ((Number) quote.get("loyalty_discount")).doubleValue() : 0;

    double total = quote.get("total") instanceof Number
        ? ((Number) quote.get("total")).doubleValue() : 0;
%>

<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Confirm Booking - MediBook</title>

    <style>
        body {
            font-family: Arial, sans-serif;
            background: #f4f6f9;
            padding: 30px;
            margin: 0;
        }

        .container {
            background: white;
            max-width: 500px;
            margin: auto;
            padding: 30px;
            border-radius: 12px;
            box-shadow: 0 2px 10px #ddd;
        }

        h2 {
            color: #2878c7;
            text-align: center;
        }

        h3 {
            color: #333;
            margin-top: 25px;
        }

        .price {
            background: #f0f6fc;
            padding: 15px;
            border-radius: 8px;
            margin: 15px 0;
        }

        .price p {
            display: flex;
            justify-content: space-between;
            gap: 10px;
            margin: 15px 0;
            color: #444;
        }

        .discount {
            color: #16834a;
        }

        .total {
            border-top: 2px solid #2878c7;
            padding-top: 15px;
            margin-top: 15px;
            font-size: 19px;
            color: #176b87;
        }

        .details {
            background: #fafafa;
            padding: 15px;
            border-radius: 8px;
            margin: 15px 0;
        }

        .details p {
            margin: 10px 0;
        }

        textarea {
            width: 100%;
            padding: 10px;
            margin: 10px 0;
            box-sizing: border-box;
            border: 1px solid #ccc;
            border-radius: 6px;
        }

        button {
            width: 100%;
            padding: 12px;
            background: #2878c7;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 16px;
        }

        button:hover {
            background: #1d609f;
        }

        label {
            font-weight: bold;
        }
    </style>
</head>

<body>

<div class="container">

    <h2>Booking Summary</h2>

    <div class="price">

        <p>
            <span>Booking Fee</span>
            <strong><%= String.format(Locale.US, "%.2f EGP", bookingFee) %></strong>
        </p>

        <p>
            <span>Consultation Fee</span>
            <strong><%= String.format(Locale.US, "%.2f EGP", consultationFee) %></strong>
        </p>

        <p class="discount">
            <span>Insurance Covered</span>
            <strong>-<%= String.format(Locale.US, "%.2f EGP", insuranceCovered) %></strong>
        </p>

        <p class="discount">
            <span>Loyalty Discount</span>
            <strong>-<%= String.format(Locale.US, "%.2f EGP", loyaltyDiscount) %></strong>
        </p>

        <p class="total">
            <strong>Total</strong>
            <strong><%= String.format(Locale.US, "%.2f EGP", total) %></strong>
        </p>

    </div>

    <h3>Booking Details</h3>

    <div class="details">
        <p><strong>Doctor ID:</strong> <%= doctorId %></p>
        <p><strong>Slot ID:</strong> <%= slotId %></p>
    </div>

    <form action="book" method="post">

        <input type="hidden"
               name="doctor_id"
               value="<%= doctorId %>">

        <input type="hidden"
               name="slot_id"
               value="<%= slotId %>">

        <label>Reason for Visit</label>

        <textarea
            name="reason"
            rows="4"
            placeholder="Describe your reason for visiting..."
            required></textarea>

        <button type="submit">Confirm Booking</button>

    </form>

</div>

</body>
</html>
