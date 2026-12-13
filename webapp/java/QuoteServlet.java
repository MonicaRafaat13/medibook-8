
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.http.*;

import java.util.Map;

import com.google.gson.*;
import com.google.gson.reflect.TypeToken;

@WebServlet("/quote")
public class QuoteServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newHttpClient();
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

            if (json.has("message")) {
                return json.get("message").getAsString();
            }

            if (json.has("error")) {
                return json.get("error").getAsString();
            }

            if (json.has("detail")) {
                return json.get("detail").getAsString();
            }
        } catch (Exception ignored) {
        }

        return body;
    }

    private boolean isConnectionProblem(Throwable error) {
        while (error != null) {
            if (error instanceof ConnectException) {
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

            if (doctorId == null || doctorId.isBlank()
                    || slotId == null || slotId.isBlank()) {

                showError(request, response, 400,
                    "Doctor ID or Slot ID is missing.");
                return;
            }

            int doctorIdNumber = parseId(doctorId);
            int slotIdNumber = parseId(slotId);

            // Build JSON using Gson
            JsonObject body = new JsonObject();
            body.addProperty("patient_id", patientId);
            body.addProperty("doctor_id", doctorIdNumber);

            // Call Billing quote endpoint
            HttpRequest quoteRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.BILLING_SERVICE_URL
                    + "/api/billing/quote"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                    gson.toJson(body)))
                .build();

            HttpResponse<String> quoteResponse = client.send(
                quoteRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            // Check HTTP status
            if (quoteResponse.statusCode() < 200 ||
                    quoteResponse.statusCode() >= 300) {

                showError(request, response,
                    quoteResponse.statusCode(),
                    getServiceMessage(quoteResponse.body()));
                return;
            }

            // Read price breakdown
            Map<String, Object> quote = gson.fromJson(
                quoteResponse.body(),
                new TypeToken<Map<String, Object>>() {}.getType()
            );

            // Send data to book.jsp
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

        } catch (Exception e) {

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
