


import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.http.*;
import java.time.Duration;
import java.util.Map;

import com.google.gson.*;
import com.google.gson.reflect.TypeToken;

@WebServlet("/quote")
public class QuoteServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
            .build();

    private final Gson gson = new Gson();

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
            // Response is not valid JSON
        }

        return "Unable to complete your request. Please try again.";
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

            // Get patient ID from session
            Object patientValue = session.getAttribute("patient_id");

            if (!(patientValue instanceof Number)) {
                showError(request, response, 400,
                        "Invalid patient session. Please log in again.");
                return;
            }

            int patientId = ((Number) patientValue).intValue();

            // Get doctor and slot IDs from the request
            String doctorId = request.getParameter("doctor_id");
            String slotId = request.getParameter("slot_id");

            if (doctorId == null || doctorId.isBlank()
                    || slotId == null || slotId.isBlank()) {

                showError(request, response, 400,
                        "Doctor ID or Slot ID is missing.");
                return;
            }

            int doctorIdNumber = parseId(doctorId);
            int slotIdNumber = parseId(slotId);

            if (doctorIdNumber <= 0 || slotIdNumber <= 0) {
                showError(request, response, 400,
                        "Invalid Doctor ID or Slot ID.");
                return;
            }

            // Build JSON request body
            JsonObject body = new JsonObject();
            body.addProperty("patient_id", patientId);
            body.addProperty("doctor_id", doctorIdNumber);

            // Create request to Billing Service
            HttpRequest quoteRequest = HttpRequest.newBuilder()
                    .uri(URI.create(
                            AppConfig.BILLING_SERVICE_URL
                                    + "/api/billing/quote"))
                    .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            gson.toJson(body)))
                    .build();

            // Send request
            HttpResponse<String> quoteResponse = client.send(
                    quoteRequest,
                    HttpResponse.BodyHandlers.ofString()
            );

            // Check service response status
            if (quoteResponse.statusCode() < 200 ||
                    quoteResponse.statusCode() >= 300) {

                showError(request, response,
                        quoteResponse.statusCode(),
                        getServiceMessage(quoteResponse.body()));
                return;
            }

            // Convert JSON response to Map
            Map<String, Object> quote = gson.fromJson(
                    quoteResponse.body(),
                    new TypeToken<Map<String, Object>>() {}.getType()
            );

            if (quote == null) {
                showError(request, response, 500,
                        "Invalid response from Billing Service.");
                return;
            }

            // Send quote data to book.jsp
            request.setAttribute("quote", quote);
            request.setAttribute("doctorId",
                    String.valueOf(doctorIdNumber));
            request.setAttribute("slotId",
                    String.valueOf(slotIdNumber));

            request.getRequestDispatcher("book.jsp")
                    .forward(request, response);

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();

            showError(request, response, 503,
                    "The request was interrupted. Please try again.");

        } catch (NumberFormatException e) {

            showError(request, response, 400,
                    "Invalid Doctor ID or Slot ID.");

        } catch (Exception e) {

            // Temporary debugging: print the real error in Tomcat logs
            e.printStackTrace();

            if (isConnectionProblem(e)) {

                showError(request, response, 503,
                        "This service is temporarily unavailable, please try again.");

            } else {

                showError(request, response, 500,
                        "Unable to calculate booking price. Please try again.");
            }
        }
    }
}
