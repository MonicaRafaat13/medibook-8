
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
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;

import com.google.gson.*;
import com.google.gson.reflect.TypeToken;

@WebServlet("/doctor-dashboard")
public class DoctorDashboardServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
            .build();

    private final Gson gson = new Gson();

    private static final String DOWN_MESSAGE =
            "This service is temporarily unavailable, please try again";

    private HttpResponse<String> sendGet(String url)
            throws IOException, InterruptedException {

        HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                .header("Accept", "application/json")
                .GET()
                .build();

        return client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString()
        );
    }

    private JsonArray getArray(String body, String wrapper) {

        JsonElement result = JsonParser.parseString(body);

        if (result.isJsonArray()) {
            return result.getAsJsonArray();
        }

        if (result.isJsonObject()
                && result.getAsJsonObject().has(wrapper)
                && result.getAsJsonObject().get(wrapper).isJsonArray()) {

            return result.getAsJsonObject().getAsJsonArray(wrapper);
        }

        return new JsonArray();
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

        return "Unable to load dashboard data.";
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

            // 1. Get all doctors.
            String doctorsUrl =
                    AppConfig.DOCTOR_SERVICE_URL + "/api/doctors";

            HttpResponse<String> doctorsResponse =
                    sendGet(doctorsUrl);

            if (doctorsResponse.statusCode() != 200) {

                handleServiceError(
                        request, response, doctorsResponse
                );
                return;
            }

            JsonArray doctorsArray =
                    getArray(doctorsResponse.body(), "doctors");

            List<Map<String, Object>> doctors =
                    gson.fromJson(
                            doctorsArray,
                            new TypeToken<List<Map<String, Object>>>() {}.getType()
                    );

            if (doctors == null) {
                doctors = new java.util.ArrayList<>();
            }

            // Convert doctor IDs to integers.
            for (Map<String, Object> doctor : doctors) {

                Object id = doctor.get("doctor_id");

                if (id instanceof Number) {
                    doctor.put(
                            "doctor_id",
                            ((Number) id).intValue()
                    );
                }
            }

            request.setAttribute("doctors", doctors);

            // 2. Read selected doctor and date.
            String doctorId = request.getParameter("doctor_id");
            String selectedDate = request.getParameter("date");

            request.setAttribute("selectedDoctorId", doctorId);
            request.setAttribute("selectedDate", selectedDate);

            // No selection yet.
            if (doctorId == null || doctorId.isBlank()
                    || selectedDate == null || selectedDate.isBlank()) {

                request.setAttribute("appointments", null);

                request.getRequestDispatcher("doctor.jsp")
                        .forward(request, response);
                return;
            }

            // 3. Validate selected values.
            int parsedDoctorId = Integer.parseInt(doctorId);

            if (parsedDoctorId <= 0) {

                showError(request, response, 400,
                        "Please select a valid doctor and date.");
                return;
            }

            LocalDate.parse(selectedDate);

            // 4. Get appointments.
            String appointmentsUrl =
                    AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments?doctor_id=" + parsedDoctorId
                    + "&date=" + URLEncoder.encode(
                            selectedDate,
                            StandardCharsets.UTF_8
                    );

            HttpResponse<String> appointmentsResponse =
                    sendGet(appointmentsUrl);

            if (appointmentsResponse.statusCode() != 200) {

                handleServiceError(
                        request, response, appointmentsResponse
                );
                return;
            }

            JsonArray appointmentsArray =
                    getArray(
                            appointmentsResponse.body(),
                            "appointments"
                    );

            List<Map<String, Object>> appointments =
                    gson.fromJson(
                            appointmentsArray,
                            new TypeToken<List<Map<String, Object>>>() {}.getType()
                    );

            if (appointments == null) {
                appointments = new java.util.ArrayList<>();
            }

            // Convert appointment IDs to integers.
            for (Map<String, Object> appointment : appointments) {

                Object id = appointment.get("appointment_id");

                if (id instanceof Number) {
                    appointment.put(
                            "appointment_id",
                            ((Number) id).intValue()
                    );
                }
            }

            request.setAttribute("appointments", appointments);

            request.getRequestDispatcher("doctor.jsp")
                    .forward(request, response);

        } catch (NumberFormatException e) {

            e.printStackTrace();

            showError(request, response, 400,
                    "Please select a valid doctor and date.");

        } catch (DateTimeParseException e) {

            e.printStackTrace();

            showError(request, response, 400,
                    "Please select a valid doctor and date.");

        } catch (InterruptedException e) {

            e.printStackTrace();
            Thread.currentThread().interrupt();

            showError(request, response, 503, DOWN_MESSAGE);

        } catch (IOException e) {

            e.printStackTrace();

            showError(request, response, 503, DOWN_MESSAGE);

        } catch (Exception e) {

            e.printStackTrace();

            if (isConnectionProblem(e)) {

                showError(request, response, 503, DOWN_MESSAGE);

            } else {

                showError(request, response, 500,
                        "Unable to load doctor dashboard. Please try again.");
            }
        }
    }
}
