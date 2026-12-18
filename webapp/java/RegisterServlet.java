
import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.google.gson.Gson;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/register")
public class RegisterServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
            .build();

    private final Gson gson = new Gson();

    private void showError(HttpServletRequest request,
                           HttpServletResponse response,
                           int status,
                           String message)
            throws ServletException, IOException {

        response.setStatus(status);

        request.setAttribute("errorMessage", message);

        // Preserve form values except password
        request.setAttribute("name", request.getParameter("name"));
        request.setAttribute("email", request.getParameter("email"));
        request.setAttribute("phone", request.getParameter("phone"));
        request.setAttribute("insurance",
            request.getParameter("insurance_plan_code"));

        request.getRequestDispatcher("register.jsp")
               .forward(request, response);
    }

    private String getServiceMessage(String body) {

        try {
            JsonObject json = JsonParser.parseString(body)
                                        .getAsJsonObject();

            if (json.has("error") && json.get("error").isJsonObject()) {

                JsonObject error = json.getAsJsonObject("error");

                if (error.has("message")
                        && !error.get("message").isJsonNull()) {
                    return error.get("message").getAsString();
                }
            }

            if (json.has("message")
                    && !json.get("message").isJsonNull()) {
                return json.get("message").getAsString();
            }

            if (json.has("error")
                    && !json.get("error").isJsonNull()) {
                return json.get("error").getAsString();
            }

            if (json.has("detail")
                    && !json.get("detail").isJsonNull()) {
                return json.get("detail").getAsString();
            }

        } catch (Exception ignored) {
        }

        return "Registration failed. Please check your data.";
    }

    private boolean isConnectionProblem(Throwable error) {

        while (error != null) {

            if (error instanceof ConnectException ||
                    error instanceof HttpTimeoutException) {
                return true;
            }

            error = error.getCause();
        }

        return false;
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {

        request.setCharacterEncoding("UTF-8");

        String name = request.getParameter("name");
        String email = request.getParameter("email");
        String phone = request.getParameter("phone");
        String password = request.getParameter("password");
        String insurance = request.getParameter("insurance_plan_code");

        try {

            // Basic validation
            if (name == null || name.isBlank()
                    || email == null || email.isBlank()
                    || phone == null || phone.isBlank()
                    || password == null || password.isBlank()) {

                showError(request, response, 400,
                    "Please fill in all required fields.");
                return;
            }

            // Build JSON using Gson
            JsonObject data = new JsonObject();

            data.addProperty("name", name.trim());
            data.addProperty("email", email.trim());
            data.addProperty("phone", phone.trim());
            data.addProperty("password", password);

            if (insurance != null && !insurance.isBlank()) {
                data.addProperty("insurance_plan_code", insurance);
            }

            // Call Patient Service
            HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.PATIENT_SERVICE_URL
                    + "/api/patients/register"))
                .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                    gson.toJson(data)))
                .build();

            HttpResponse<String> apiResponse = client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            int status = apiResponse.statusCode();

            // Successful registration
            if (status == 201) {
                response.sendRedirect("login.jsp");
                return;
            }

            // Registration failed
            showError(request, response,
                status,
                getServiceMessage(apiResponse.body()));

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();

            showError(request, response, 503,
                "The request was interrupted. Please try again.");

        } catch (Exception e) {

            if (isConnectionProblem(e)) {

                showError(request, response, 503,
                    "This service is temporarily unavailable, please try again.");

            } else {

                showError(request, response, 500,
                    "Unable to complete registration. Please try again.");
            }
        }
    }
}
