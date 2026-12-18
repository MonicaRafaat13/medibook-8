

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.URLEncoder;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.LocalDate;

import com.google.gson.*;

@WebServlet("/complete")
public class CompleteServlet extends HttpServlet {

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

        request.getRequestDispatcher("error.jsp")
                .forward(request, response);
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

        return "Unable to complete this appointment.";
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

            // 1. Read appointment ID.
            String appointmentIdParam =
                    request.getParameter("appointment_id");

            if (appointmentIdParam == null ||
                    appointmentIdParam.isBlank()) {

                showError(request, response, 400,
                        "Appointment ID is required.");
                return;
            }

            int appointmentId =
                    Integer.parseInt(appointmentIdParam);

            if (appointmentId <= 0) {

                showError(request, response, 400,
                        "Invalid appointment ID.");
                return;
            }

            // 2. Read doctor ID and date.
            String doctorId = request.getParameter("doctor_id");
            String date = request.getParameter("date");

            if (doctorId == null || doctorId.isBlank()
                    || date == null || date.isBlank()) {

                showError(request, response, 400,
                        "Doctor and date are required.");
                return;
            }

            int parsedDoctorId = Integer.parseInt(doctorId);

            if (parsedDoctorId <= 0) {

                showError(request, response, 400,
                        "Invalid doctor ID.");
                return;
            }

            // Validate date format.
            LocalDate.parse(date);

            // 3. Call Appointment Service.
            String url = AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments/" + appointmentId
                    + "/complete";

            HttpRequest apiRequest = HttpRequest.newBuilder()
                    .uri(URI.create(url))
                    .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                    .header("Accept", "application/json")
                    .PUT(HttpRequest.BodyPublishers.noBody())
                    .build();

            HttpResponse<String> apiResponse = client.send(
                    apiRequest,
                    HttpResponse.BodyHandlers.ofString()
            );

            // 4. Check response status.
            int status = apiResponse.statusCode();

            if (status >= 200 && status < 300) {

                String redirectUrl = request.getContextPath()
                        + "/doctor-dashboard?doctor_id="
                        + parsedDoctorId
                        + "&date="
                        + URLEncoder.encode(
                                date,
                                StandardCharsets.UTF_8
                        );

                response.sendRedirect(redirectUrl);
                return;
            }

            // 5. Handle service error.
            String message =
                    getServiceMessage(apiResponse.body());

            if (status >= 500) {
                status = 503;
                message = DOWN_MESSAGE;
            }

            showError(request, response, status, message);

        } catch (NumberFormatException e) {

            showError(request, response, 400,
                    "Invalid appointment or doctor ID.");

        } catch (java.time.format.DateTimeParseException e) {

            showError(request, response, 400,
                    "Invalid date format.");

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();

            showError(request, response, 503, DOWN_MESSAGE);

        } catch (IOException e) {

            showError(request, response, 503, DOWN_MESSAGE);

        } catch (Exception e) {

            if (isConnectionProblem(e)) {

                showError(request, response, 503, DOWN_MESSAGE);

            } else {

                showError(request, response, 500,
                        "Unable to complete appointment. Please try again.");
            }
        }
    }
}
