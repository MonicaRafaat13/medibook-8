


import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.http.*;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.lang.reflect.Type;

import com.google.gson.*;
import com.google.gson.reflect.TypeToken;

@WebServlet("/slots")
public class SlotServlet extends HttpServlet {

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
        }

        return "Unable to complete your request. Please try again.";
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        HttpSession session = request.getSession(false);

        if (session == null ||
                session.getAttribute("patient_id") == null) {

            response.sendRedirect("login.jsp");
            return;
        }

        try {
            String doctorId = request.getParameter("doctor_id");

            if (doctorId == null || doctorId.isBlank()) {
                response.sendRedirect("doctors");
                return;
            }

            int doctorIdNumber = parseId(doctorId);
            doctorId = String.valueOf(doctorIdNumber);

            // Get doctor details
            HttpRequest doctorRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.DOCTOR_SERVICE_URL
                    + "/api/doctors/" + doctorId))
                .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                .GET()
                .build();

            HttpResponse<String> doctorResponse = client.send(
                doctorRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            if (doctorResponse.statusCode() < 200 ||
                    doctorResponse.statusCode() >= 300) {

                showError(request, response,
                    doctorResponse.statusCode(),
                    getServiceMessage(doctorResponse.body()));
                return;
            }

            JsonElement doctorResult =
                JsonParser.parseString(doctorResponse.body());

            if (doctorResult.isJsonObject()
                    && doctorResult.getAsJsonObject().has("doctor")) {

                doctorResult =
                    doctorResult.getAsJsonObject().get("doctor");
            }

            Map<String, Object> doctor = gson.fromJson(
                doctorResult,
                new TypeToken<Map<String, Object>>() {}.getType()
            );

            // Get available slots
            HttpRequest slotsRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.DOCTOR_SERVICE_URL
                    + "/api/doctors/" + doctorId + "/slots"))
                .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                .GET()
                .build();

            HttpResponse<String> slotsResponse = client.send(
                slotsRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            if (slotsResponse.statusCode() < 200 ||
                    slotsResponse.statusCode() >= 300) {

                showError(request, response,
                    slotsResponse.statusCode(),
                    getServiceMessage(slotsResponse.body()));
                return;
            }

            JsonElement slotsResult =
                JsonParser.parseString(slotsResponse.body());

            JsonArray slotsArray;

            if (slotsResult.isJsonArray()) {
                slotsArray = slotsResult.getAsJsonArray();
            } else {
                slotsArray = slotsResult.getAsJsonObject()
                    .getAsJsonArray("slots");
            }

            Type listType =
                new TypeToken<List<Map<String, Object>>>() {}.getType();

            List<Map<String, Object>> slots =
                gson.fromJson(slotsArray, listType);

            request.setAttribute("doctor", doctor);
            request.setAttribute("slots", slots);

            request.getRequestDispatcher("slots.jsp")
                   .forward(request, response);

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();

            showError(request, response, 503,
                "The request was interrupted. Please try again.");

        } catch (Exception e) {

            if (isConnectionProblem(e)) {

                showError(request, response, 503,
                    "This service is temporarily unavailable, please try again.");

            } else if (e instanceof NumberFormatException) {

                showError(request, response, 400,
                    "Invalid doctor ID.");

            } else {

                showError(request, response, 500,
                    "Unable to load doctor slots. Please try again.");
            }
        }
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
}
