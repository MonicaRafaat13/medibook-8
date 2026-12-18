
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.http.*;
import java.time.Duration;

import com.google.gson.*;

@WebServlet("/book")
public class BookServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
            .build();

    private final Gson gson = new Gson();

    // Convert IDs like 3 or 3.0 to integer
    private int parseId(String value) {
        return (int) Double.parseDouble(value.trim());
    }

    private void showError(HttpServletRequest request,
                           HttpServletResponse response,
                           int status,
                           String message)
            throws ServletException, IOException {

        response.setStatus(status);
        request.setAttribute("errorMessage", message);

        request.getRequestDispatcher("error.jsp")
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

        return "Unable to complete your booking. Please try again.";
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

        HttpSession session = request.getSession(false);

        if (session == null ||
                session.getAttribute("patient_id") == null) {

            response.sendRedirect("login.jsp");
            return;
        }

        try {
            Object patientValue = session.getAttribute("patient_id");

            if (!(patientValue instanceof Number)) {

                showError(request, response, 400,
                    "Invalid patient session. Please log in again.");
                return;
            }

            int patientId = ((Number) patientValue).intValue();

            String doctorId = request.getParameter("doctor_id");
            String slotId = request.getParameter("slot_id");
            String reason = request.getParameter("reason");

            if (doctorId == null || doctorId.isBlank()
                    || slotId == null || slotId.isBlank()
                    || reason == null || reason.isBlank()) {

                showError(request, response, 400,
                    "Doctor ID, Slot ID or Reason is missing.");
                return;
            }

            int doctorIdNumber = parseId(doctorId);
            int slotIdNumber = parseId(slotId);

            if (doctorIdNumber <= 0 || slotIdNumber <= 0) {

                showError(request, response, 400,
                    "Invalid Doctor ID or Slot ID.");
                return;
            }

            // Build JSON using Gson
            JsonObject body = new JsonObject();

            body.addProperty("patient_id", patientId);
            body.addProperty("doctor_id", doctorIdNumber);
            body.addProperty("slot_id", slotIdNumber);
            body.addProperty("reason", reason.trim());

            // Call Appointment Service
            HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments/book"))
                .timeout(Duration.ofSeconds(25))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                    gson.toJson(body)))
                .build();

            HttpResponse<String> apiResponse = client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            // Successful booking
            if (apiResponse.statusCode() == 201
                    || apiResponse.statusCode() == 200) {

                JsonObject result = JsonParser.parseString(
                    apiResponse.body()
                ).getAsJsonObject();

                request.setAttribute("appointment", result);

                request.getRequestDispatcher("confirmation.jsp")
                       .forward(request, response);

                return;
            }

            // Handle service errors
            showError(request, response,
                apiResponse.statusCode(),
                getServiceMessage(apiResponse.body()));

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();

            showError(request, response, 503,
                "The request was interrupted. Please try again.");

        } catch (NumberFormatException e) {

            showError(request, response, 400,
                "Invalid Doctor ID or Slot ID.");

        } catch (Exception e) {

            if (isConnectionProblem(e)) {

                showError(request, response, 503,
                    "This service is temporarily unavailable, please try again.");

            } else {

                showError(request, response, 500,
                    "Unable to complete your booking. Please try again.");
            }
        }
    }
}
