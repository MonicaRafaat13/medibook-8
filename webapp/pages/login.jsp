
<%@ page contentType="text/html;charset=UTF-8" %>
<!DOCTYPE html>
<html>
<head>
    <title>MediBook - Login</title>
    <style>
        body {
            font-family: Arial;
            background: #f1f5f9;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            margin: 0;
        }
        .container {
            background: white;
            padding: 40px;
            width: 350px;
            border-radius: 15px;
            box-shadow: 0 5px 20px #ddd;
        }
        h2 { color: #176b87; text-align: center; }
        input, button {
            width: 100%;
            padding: 13px;
            margin: 12px 0;
            box-sizing: border-box;
            border: 1px solid #ddd;
            border-radius: 7px;
        }
        button {
            background: #176b87;
            color: white;
            border: none;
            cursor: pointer;
        }
        p { text-align: center; }
        a { color: #176b87; }
    </style>
</head>
<body>

<div class="container">
    <h2>Welcome Back</h2>
    <p>Login to your MediBook account</p>

    <form action="login" method="post">

        <input type="email" name="email"
               placeholder="Email Address" required>

        <input type="password" name="password"
               placeholder="Password" required>

        <button type="submit">Login</button>
    </form>

    <p>Don't have an account?
        <a href="register.jsp">Register</a>
    </p>
</div>

</body>
</html>
