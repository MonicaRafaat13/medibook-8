
<%@ page contentType="text/html;charset=UTF-8" %>
<!DOCTYPE html>
<html>
<head>
    <title>MediBook - Register</title>
    <style>
        body {
            font-family: Arial;
            background: #f1f5f9;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            margin: 0;
        }
        .container {
            background: white;
            padding: 35px;
            width: 380px;
            border-radius: 15px;
            box-shadow: 0 5px 20px #ddd;
        }
        h2 { color: #176b87; text-align: center; }
        input, select, button {
            width: 100%;
            padding: 12px;
            margin: 9px 0;
            box-sizing: border-box;
            border: 1px solid #ddd;
            border-radius: 7px;
        }
        button {
            background: #176b87;
            color: white;
            border: none;
            cursor: pointer;
            font-size: 16px;
        }
        button:hover { background: #10546b; }
        p { text-align: center; }
        a { color: #176b87; }
    </style>
</head>
<body>

<div class="container">
    <h2>Create Account</h2>
    <p>Welcome to MediBook</p>

    <form action="register" method="post">

        <input type="text" name="name"
               placeholder="Full Name" required>

        <input type="email" name="email"
               placeholder="Email Address" required>

        <input type="tel" name="phone"
               placeholder="Phone Number" required
               pattern="01[0-9]{9}">

        <input type="password" name="password"
               placeholder="Password" minlength="6" required>

        <label>Insurance Plan</label>

        <select name="insurance_plan_code">
            <option value="">None</option>
            <option value="BASIC">BASIC</option>
            <option value="GOLD">GOLD</option>
            <option value="STAFF">STAFF</option>
        </select>

        <button type="submit">Register</button>
    </form>

    <p>Already have an account?
        <a href="login.jsp">Login</a>
    </p>
</div>

</body>
</html>
