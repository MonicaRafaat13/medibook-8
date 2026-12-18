
<%@ page import="java.util.List" %>
<%@ page import="java.util.Map" %>

<%!
    private String safe(Object value) {
        if (value == null) return "";

        return value.toString()
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\"", "&quot;")
            .replace("'", "&#39;");
    }
%>

<%
    List<Map<String, Object>> doctors =
        (List<Map<String, Object>>) request.getAttribute("doctors");

    List<Map<String, Object>> appointments =
        (List<Map<String, Object>>) request.getAttribute("appointments");

    String selectedDoctorId =
        (String) request.getAttribute("selectedDoctorId");

    String selectedDate =
        (String) request.getAttribute("selectedDate");

    String contextPath = request.getContextPath();
%>

<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Doctor Dashboard - MediBook</title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            font-family: Arial, sans-serif;
            background: #f4f7fb;
            margin: 0;
            padding: 30px;
            color: #263445;
        }

        .container {
            max-width: 1100px;
            margin: auto;
        }

        h1 {
            color: #173b63;
            margin-bottom: 8px;
        }

        .subtitle {
            color: #687789;
            margin-bottom: 25px;
        }

        .card {
            background: white;
            padding: 25px;
            border-radius: 12px;
            margin-bottom: 25px;
            box-shadow: 0 3px 12px rgba(0,0,0,0.06);
        }

        .filters {
            display: flex;
            gap: 15px;
            align-items: end;
            flex-wrap: wrap;
        }

        .field {
            flex: 1;
            min-width: 200px;
        }

        label {
            display: block;
            font-weight: bold;
            margin-bottom: 8px;
        }

        select, input[type="date"] {
            width: 100%;
            padding: 11px;
            border: 1px solid #ccd5df;
            border-radius: 7px;
            font-size: 15px;
        }

        button {
            background: #1769aa;
            color: white;
            border: none;
            padding: 12px 20px;
            border-radius: 7px;
            cursor: pointer;
            font-size: 14px;
        }

        button:hover {
            background: #105487;
        }

        .complete-btn {
            background: #198754;
            padding: 9px 13px;
        }

        .complete-btn:hover {
            background: #146c43;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }

        th, td {
            padding: 13px;
            text-align: left;
            border-bottom: 1px solid #e5eaf0;
        }

        th {
            background: #edf3f8;
            color: #173b63;
        }

        .status {
            font-weight: bold;
        }

        .confirmed {
            color: #1769aa;
        }

        .completed {
            color: #198754;
        }

        .cancelled {
            color: #dc3545;
        }

        .empty {
            padding: 20px;
            background: #f8fafc;
            border-radius: 8px;
            color: #687789;
            margin-top: 15px;
        }

        .back-link {
            display: inline-block;
            margin-top: 15px;
            color: #1769aa;
            text-decoration: none;
        }

        .back-link:hover {
            text-decoration: underline;
        }

        @media (max-width: 700px) {
            body {
                padding: 15px;
            }

            table {
                display: block;
                overflow-x: auto;
            }
        }
    </style>
</head>

<body>

<div class="container">

    <h1>Doctor Dashboard</h1>
    <p class="subtitle">
        View appointments and mark completed visits.
    </p>

    <!-- Doctor and Date Filters -->
    <div class="card">

        <h2>Find Appointments</h2>

        <form action="<%= contextPath %>/doctor-dashboard"
              method="GET">

            <div class="filters">

                <div class="field">
                    <label for="doctor_id">Select Doctor</label>

                    <select name="doctor_id" id="doctor_id" required>
                        <option value="">Choose a doctor</option>

                        <% if (doctors != null) {
                            for (Map<String, Object> doctor : doctors) {
                                String id = safe(doctor.get("doctor_id"));
                                String name = safe(doctor.get("name"));
                        %>

                            <option value="<%= id %>"
                                <%= id.equals(selectedDoctorId)
                                    ? "selected" : "" %>>
                                <%= name %>
                            </option>

                        <%  }
                           } %>

                    </select>
                </div>

                <div class="field">
                    <label for="date">Select Date</label>

                    <input type="date"
                           name="date"
                           id="date"
                           value="<%= safe(selectedDate) %>"
                           required>
                </div>

                <button type="submit">
                    Search
                </button>

            </div>
        </form>
    </div>

    <!-- Appointments -->
    <% if (selectedDoctorId != null && selectedDate != null) { %>

        <div class="card">

            <h2>Appointments</h2>

            <% if (appointments == null || appointments.isEmpty()) { %>

                <div class="empty">
                    No appointments found for this doctor on the selected date.
                </div>

            <% } else { %>

                <table>
                    <thead>
                        <tr>
                            <th>Appointment ID</th>
                            <th>Patient Name</th>
                            <th>Time</th>
                            <th>Reason</th>
                            <th>Status</th>
                            <th>Action</th>
                        </tr>
                    </thead>

                    <tbody>

                    <% for (Map<String, Object> appointment : appointments) {

                        String appointmentId =
                            safe(appointment.get("appointment_id"));

                        String patientName =
                            safe(appointment.get("patient_name"));

                        String startTime =
                            safe(appointment.get("start_time"));

                        String reason =
                            safe(appointment.get("reason"));

                        String status =
                            safe(appointment.get("status"));

                        String statusClass = status.toLowerCase();
                    %>

                        <tr>
                            <td><%= appointmentId %></td>
                            <td><%= patientName %></td>
                            <td><%= startTime %></td>
                            <td><%= reason %></td>

                            <td>
                                <span class="status <%= statusClass %>">
                                    <%= status %>
                                </span>
                            </td>

                            <td>
                                <% if ("CONFIRMED".equalsIgnoreCase(status)) { %>

                                    <form action="<%= contextPath %>/complete"
                                          method="POST">

                                        <input type="hidden"
                                               name="appointment_id"
                                               value="<%= appointmentId %>">

                                        <input type="hidden"
                                               name="doctor_id"
                                               value="<%= safe(selectedDoctorId) %>">

                                        <input type="hidden"
                                               name="date"
                                               value="<%= safe(selectedDate) %>">

                                        <button type="submit"
                                                class="complete-btn">
                                            Mark Completed
                                        </button>
                                    </form>

                                <% } else { %>
                                    -
                                <% } %>
                            </td>
                        </tr>

                    <% } %>

                    </tbody>
                </table>

            <% } %>

        </div>

    <% } %>

    <a class="back-link"
       href="<%= contextPath %>/doctors">
        Back to Doctors
    </a>

</div>

</body>
</html>
