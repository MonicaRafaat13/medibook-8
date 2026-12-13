
<%@ page contentType="text/html;charset=UTF-8" language="java" %>

<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>MediBook - Error</title>
</head>
<body>
    <h2>Something went wrong</h2>

    <p>
        <%= request.getAttribute("errorMessage") != null
            ? request.getAttribute("errorMessage")
            : "Please try again later." %>
    </p>

    <a href="doctors">Back to Doctors</a>
</body>
</html>
