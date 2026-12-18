
<%@ page contentType="text/html; charset=UTF-8"
         pageEncoding="UTF-8" %>

<%
    String errorMessage =
            (String) request.getAttribute("errorMessage");

    if (errorMessage == null || errorMessage.isBlank()) {
        errorMessage =
                "An unexpected error occurred. Please try again.";
    }

    // Escape HTML special characters
    errorMessage = errorMessage.replace("&", "&amp;");
    errorMessage = errorMessage.replace("<", "&lt;");
    errorMessage = errorMessage.replace(">", "&gt;");
    errorMessage = errorMessage.replace("\"", "&quot;");
    errorMessage = errorMessage.replace("'", "&#x27;");
%>

<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Service Error - MediBook</title>

    <style>
        body {
            font-family: Arial, sans-serif;
            background: #f4f7fb;
            margin: 0;
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
        }

        .error-container {
            background: white;
            width: 90%;
            max-width: 450px;
            padding: 35px;
            border-radius: 12px;
            text-align: center;
            box-shadow: 0 4px 15px rgba(0,0,0,0.08);
        }

        h2 {
            color: #c0392b;
        }

        p {
            color: #555;
            line-height: 1.6;
        }

        a {
            display: inline-block;
            margin-top: 20px;
            padding: 10px 22px;
            background: #2563eb;
            color: white;
            text-decoration: none;
            border-radius: 6px;
        }

        a:hover {
            background: #1d4ed8;
        }
    </style>
</head>

<body>

    <div class="error-container">

        <h2>Something Went Wrong</h2>

        <p><%= errorMessage %></p>

        <a href="<%= request.getContextPath() %>/doctors">
            Back to Doctors
        </a>

    </div>

</body>
</html>
