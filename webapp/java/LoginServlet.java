

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import com.google.gson.*;

@WebServlet("/login")
public class LoginServlet extends HttpServlet {

    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
            .build();

    private static final Gson gson = new Gson();

    private static final String DOWN_MESSAGE =
            "This service is temporarily unavailable, please try again.";

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        response.sendRedirect(request.getContextPath() + "/login.jsp");
    }

    private void showError(HttpServletRequest request,
                           HttpServletResponse response,
                           int status,
                           String message)
            throws ServletException, IOException {

        response.setStatus(status);

        request.setAttribute("errorMessage", message);
        request.setAttribute("backPage", "login.jsp");

        request.getRequestDispatcher("/error.jsp")
               .forward(request, response);
    }

    private String extractErrorMessage(String body) {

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

            if (json.has("detail")
                    && !json.get("detail").isJsonNull()) {
                return json.get("detail").getAsString();
            }

        } catch (Exception ignored) {
        }

        return "Unable to log in. Please check your email and password.";
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {

        request.setCharacterEncoding("UTF-8");

        String email = request.getParameter("email");
        String password = request.getParameter("password");

        // Validate input
        if (email == null || email.isBlank()
                || password == null || password.isBlank()) {

            showError(request, response, 400,
                    "Please enter your email and password.");
            return;
        }

        try {
            // Build JSON using Gson
            JsonObject body = new JsonObject();

            body.addProperty("email", email.trim());
            body.addProperty("password", password);

            // Call Patient Service
            HttpRequest apiRequest = HttpRequest.newBuilder()
                    .uri(URI.create(
                            AppConfig.PATIENT_SERVICE_URL
                            + "/api/patients/login"))
                    .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            gson.toJson(body)))
                    .build();

            HttpResponse<String> apiResponse = CLIENT.send(
                    apiRequest,
                    HttpResponse.BodyHandlers.ofString()
            );

            // Check HTTP status
            if (apiResponse.statusCode() != 200) {

                showError(request, response,
                        apiResponse.statusCode(),
                        extractErrorMessage(apiResponse.body()));
                return;
            }

            // Read login response
            JsonObject result = JsonParser.parseString(
                    apiResponse.body()
            ).getAsJsonObject();

            if (!result.has("patient_id")
                    || !result.has("name")
                    || result.get("patient_id").isJsonNull()
                    || result.get("name").isJsonNull()) {

                showError(request, response, 502,
                        "Unexpected reply from the patient service. Please try again.");
                return;
            }

            int patientId = result.get("patient_id").getAsInt();
            String name = result.get("name").getAsString();

            // Create a fresh session after successful login
            HttpSession old = request.getSession(false);

            if (old != null) {
                old.invalidate();
            }

            HttpSession session = request.getSession(true);

            session.setAttribute("patient_id", patientId);
            session.setAttribute("patient_name", name);

            response.sendRedirect(
                    request.getContextPath() + "/doctors"
            );

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();

            showError(request, response, 503,
                    "The request was interrupted. Please try again.");

        } catch (IOException e) {

            showError(request, response, 503, DOWN_MESSAGE);

        } catch (JsonParseException | IllegalStateException |
                 NumberFormatException e) {

            showError(request, response, 502,
                    "Unexpected reply from the patient service. Please try again.");

        } catch (Exception e) {

            showError(request, response, 500,
                    "Unable to log in. Please try again.");
        }
    }
}
