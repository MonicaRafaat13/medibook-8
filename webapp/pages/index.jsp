
<%@ page contentType="text/html;charset=UTF-8" %>
<%@ page import="java.util.*" %>

<%
    if (session.getAttribute("patient_id") == null) {
        response.sendRedirect("login.jsp");
        return;
    }

    List<Map<String, Object>> doctors =
        (List<Map<String, Object>>) request.getAttribute("doctors");
%>

<!DOCTYPE html>
<html>
<head>
    <title>MediBook - Doctors</title>
    <style>
        body {
            font-family: Arial;
            background: #f1f5f9;
            margin: 0;
        }
        header {
            background: #176b87;
            color: white;
            padding: 20px 40px;
            display: flex;
            justify-content: space-between;
        }
        .container { padding: 35px; }
        .filter { margin-bottom: 25px; }
        select, button {
            padding: 10px;
            border-radius: 7px;
            border: 1px solid #ddd;
        }
        .doctors {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
            gap: 20px;
        }
        .card {
            background: white;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 3px 12px #ddd;
        }
        h2 { color: #176b87; }
        .specialty { color: #64748b; }
        .price { font-weight: bold; color: #176b87; }
        .btn {
            display: inline-block;
            background: #176b87;
            color: white;
            padding: 10px 18px;
            text-decoration: none;
            border-radius: 7px;
        }
    </style>
</head>
<body>

<header>
    <h2 style="color:white;margin:0;">MediBook</h2>

    <div style="display:flex; gap:25px; align-items:center;">
        <a href="doctor-dashboard" style="color:white; text-decoration:none;">
            Doctor Dashboard
        </a>

        <a href="logout" style="color:white; text-decoration:none;">
            Logout
        </a>
    </div>
</header>

<div class="container">

    <h1>Find Your Doctor</h1>
    <p>Choose the right doctor for your health.</p>

    <form action="doctors" method="get" class="filter">
        <label>Filter by Specialty:</label>

        <select name="specialty">
            <option value="">All Specialties</option>
            <option value="Cardiology">Cardiology</option>
            <option value="ENT">ENT</option>
            <option value="Dermatology">Dermatology</option>
            <option value="Pediatrics">Pediatrics</option>
            <option value="Dentistry">Dentistry</option>
        </select>

        <button type="submit">Search</button>
    </form>

    <div class="doctors">

        <% if (doctors != null && !doctors.isEmpty()) {
            for (Map<String, Object> doctor : doctors) {
        %>

            <div class="card">
                <h2><%= doctor.get("name") %></h2>

                <p class="specialty">
                    <%= doctor.get("specialty") %>
                </p>

                <p class="price">
                    Consultation Fee:
                   <%= String.format(java.util.Locale.US, "%.2f",
    Double.parseDouble(doctor.get("consultation_fee").toString())) %> EGP
                </p>

                <p>Room: <%= doctor.get("room") %></p>

                <a class="btn"
                   href="slots?doctor_id=<%= doctor.get("doctor_id") %>">
                    View Available Slots
                </a>
            </div>

        <% }
        } else { %>

            <p>No doctors available. Please try again.</p>

        <% } %>

    </div>

</div>

</body>
</html>
