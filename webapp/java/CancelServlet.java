
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.http.*;
import java.time.Duration;

import com.google.gson.*;

@WebServlet("/cancel")
public class CancelServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
            .build();

    private static final String DOWN_MESSAGE =
            "This service is temporarily unavailable, please try again";

    private void showError(HttpServletRequest request,
                           HttpServletResponse response,
                           int status,
                           String message)
            throws ServletException, IOException {

        response.setStatus(status);
        request.setAttribute("errorMessage", message);

        request.getRequestDispatcher("/error.jsp")
                .forward(request, response);
    }

    private HttpResponse<String> sendRequest(
            String url, String method)
            throws IOException, InterruptedException {

        HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(25))
                .header("Accept", "application/json")
                .method(method, HttpRequest.BodyPublishers.noBody())
                .build();

        return client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString()
        );
    }

    private String getServiceMessage(String body) {
        try {
            JsonObject result =
                    JsonParser.parseString(body).getAsJsonObject();

            if (result.has("error")) {
                JsonElement error = result.get("error");

                if (error.isJsonObject()
                        && error.getAsJsonObject().has("message")) {
                    return error.getAsJsonObject()
                            .get("message").getAsString();
                }

                if (error.isJsonPrimitive()) {
                    return error.getAsString();
                }
            }

            if (result.has("message")) {
                return result.get("message").getAsString();
            }

        } catch (Exception ignored) {
        }

        return "Unable to cancel this appointment.";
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

    private void handleServiceError(HttpServletRequest request,
                                    HttpServletResponse response,
                                    HttpResponse<String> apiResponse)
            throws ServletException, IOException {

        int status = apiResponse.statusCode();
        String message = getServiceMessage(apiResponse.body());

        if (status >= 500) {
            status = 503;
            message = DOWN_MESSAGE;
        }

        showError(request, response, status, message);
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {

        HttpSession session = request.getSession(false);

        if (session == null ||
                session.getAttribute("patient_id") == null) {
            response.sendRedirect(
                    request.getContextPath() + "/login.jsp"
            );
            return;
        }

        try {
            int patientId = (int) Double.parseDouble(
                    String.valueOf(session.getAttribute("patient_id"))
            );

            if (patientId <= 0) {
                showError(request, response, 400, "Invalid patient ID.");
                return;
            }

            String appointmentIdParam =
                    request.getParameter("appointment_id");

            if (appointmentIdParam == null ||
                    appointmentIdParam.isBlank()) {
                showError(request, response, 400,
                        "Appointment ID is required.");
                return;
            }

            int appointmentId = Integer.parseInt(appointmentIdParam);

            if (appointmentId <= 0) {
                showError(request, response, 400,
                        "Invalid appointment ID.");
                return;
            }

            // Verify appointment belongs to logged-in patient.
            String appointmentsUrl =
                    AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments?patient_id=" + patientId;

            HttpResponse<String> listResponse =
                    sendRequest(appointmentsUrl, "GET");

            if (listResponse.statusCode() != 200) {
                handleServiceError(request, response, listResponse);
                return;
            }

            JsonElement listResult =
                    JsonParser.parseString(listResponse.body());

            JsonArray appointments;

            if (listResult.isJsonArray()) {
                appointments = listResult.getAsJsonArray();

            } else if (listResult.isJsonObject()
                    && listResult.getAsJsonObject().has("appointments")
                    && listResult.getAsJsonObject()
                            .get("appointments").isJsonArray()) {

                appointments = listResult.getAsJsonObject()
                        .getAsJsonArray("appointments");

            } else {
                appointments = new JsonArray();
            }

            boolean belongsToPatient = false;

            for (JsonElement element : appointments) {
                if (!element.isJsonObject()) {
                    continue;
                }

                JsonObject appointment = element.getAsJsonObject();

                if (appointment.has("appointment_id")) {
                    int currentId = (int) Double.parseDouble(
                            appointment.get("appointment_id").getAsString()
                    );

                    if (currentId == appointmentId) {
                        belongsToPatient = true;
                        break;
                    }
                }
            }

            if (!belongsToPatient) {
                showError(request, response, 404,
                        "Appointment not found.");
                return;
            }

            // Cancel appointment.
            String cancelUrl =
                    AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments/" + appointmentId + "/cancel";

            HttpResponse<String> cancelResponse =
                    sendRequest(cancelUrl, "PUT");

            if (cancelResponse.statusCode() == 200) {

                System.out.println(
                        "CANCEL SUCCESS - Appointment ID: " + appointmentId
                );

                response.sendRedirect(
                        request.getContextPath()
                        + "/my-appointments?cancelled=true"
                );
                return;
            }

            handleServiceError(request, response, cancelResponse);

        } catch (NumberFormatException e) {

            showError(request, response, 400,
                    "Invalid appointment or patient ID.");

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();
            showError(request, response, 503, DOWN_MESSAGE);

        } catch (IOException e) {

            showError(request, response, 503, DOWN_MESSAGE);

        } catch (Exception e) {

            e.printStackTrace();

            if (isConnectionProblem(e)) {
                showError(request, response, 503, DOWN_MESSAGE);
            } else {
                showError(request, response, 500,
                        "Unable to cancel appointment. Please try again.");
            }
        }
    }
}
