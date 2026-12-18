
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.List;
import java.util.Map;

import com.google.gson.*;
import com.google.gson.reflect.TypeToken;

@WebServlet("/my-appointments")
public class MyAppointmentsServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
            .build();

    private final Gson gson = new Gson();

    private int parseId(Object value) {
        return (int) Double.parseDouble(String.valueOf(value));
    }

    private JsonObject getObject(String body, String wrapper) {
        JsonElement result = JsonParser.parseString(body);

        if (result.isJsonObject()) {
            JsonObject object = result.getAsJsonObject();

            if (object.has(wrapper)
                    && object.get(wrapper).isJsonObject()) {
                return object.getAsJsonObject(wrapper);
            }

            return object;
        }

        return new JsonObject();
    }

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

    private void showError(HttpServletRequest request,
                           HttpServletResponse response,
                           int status,
                           String message)
            throws ServletException, IOException {

        response.setStatus(status);
        request.setAttribute("errorMessage", message);
        request.setAttribute("backPage", "my-appointments");

        request.getRequestDispatcher("/error.jsp")
                .forward(request, response);
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        System.out.println("MY APPOINTMENTS SERVLET STARTED");

        HttpSession session = request.getSession(false);

        if (session == null ||
                session.getAttribute("patient_id") == null) {
            response.sendRedirect(
                    request.getContextPath() + "/login.jsp"
            );
            return;
        }

        try {
            int patientId = parseId(
                    session.getAttribute("patient_id")
            );

            String url = AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments?patient_id=" + patientId;

            HttpResponse<String> appointmentsResponse = sendGet(url);

            System.out.println("APPOINTMENTS RESPONSE: "
                    + appointmentsResponse.statusCode());

            if (appointmentsResponse.statusCode() < 200 ||
                    appointmentsResponse.statusCode() >= 300) {
                showError(request, response, 503,
                        "This service is temporarily unavailable, please try again.");
                return;
            }

            JsonElement result = JsonParser.parseString(
                    appointmentsResponse.body()
            );

            JsonArray appointmentsArray;

            if (result.isJsonArray()) {
                appointmentsArray = result.getAsJsonArray();

            } else if (result.isJsonObject()
                    && result.getAsJsonObject().has("appointments")
                    && result.getAsJsonObject()
                            .get("appointments").isJsonArray()) {

                appointmentsArray = result.getAsJsonObject()
                        .getAsJsonArray("appointments");

            } else {
                showError(request, response, 502,
                        "Unexpected reply from the appointment service.");
                return;
            }

            List<Map<String, Object>> appointments =
                    gson.fromJson(
                            appointmentsArray,
                            new TypeToken<List<Map<String, Object>>>() {}.getType()
                    );

            for (Map<String, Object> appointment : appointments) {

                int appointmentId = parseId(
                        appointment.get("appointment_id")
                );

                int doctorId = parseId(
                        appointment.get("doctor_id")
                );

                int slotId = parseId(
                        appointment.get("slot_id")
                );

                appointment.put("appointment_id", appointmentId);
                appointment.put("doctor_name", "Doctor #" + doctorId);
                appointment.put("room", "Not available");
                appointment.put("slot_date", "Not available");
                appointment.put("start_time", "Not available");

                // Load doctor information.
                try {
                    HttpResponse<String> doctorResponse = sendGet(
                            AppConfig.DOCTOR_SERVICE_URL
                                    + "/api/doctors/" + doctorId
                    );

                    System.out.println("DOCTOR RESPONSE: "
                            + doctorResponse.statusCode()
                            + " | Doctor ID: " + doctorId);

                    if (doctorResponse.statusCode() >= 200 &&
                            doctorResponse.statusCode() < 300) {

                        JsonObject doctor = getObject(
                                doctorResponse.body(), "doctor"
                        );

                        if (doctor.has("name")
                                && !doctor.get("name").isJsonNull()) {
                            appointment.put("doctor_name",
                                    doctor.get("name").getAsString());
                        }

                        if (doctor.has("room")
                                && !doctor.get("room").isJsonNull()) {
                            appointment.put("room",
                                    doctor.get("room").getAsString());
                        }
                    }

                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw e;

                } catch (Exception e) {
                    System.out.println(
                            "Could not load doctor details for appointment "
                                    + appointmentId
                    );
                    e.printStackTrace();
                }

                // Load slot information.
                try {
                    HttpResponse<String> slotResponse = sendGet(
                            AppConfig.DOCTOR_SERVICE_URL
                                    + "/api/slots/" + slotId
                    );

                    System.out.println("SLOT RESPONSE: "
                            + slotResponse.statusCode()
                            + " | Slot ID: " + slotId);

                    if (slotResponse.statusCode() >= 200 &&
                            slotResponse.statusCode() < 300) {

                        JsonObject slot = getObject(
                                slotResponse.body(), "slot"
                        );

                        if (slot.has("slot_date")
                                && !slot.get("slot_date").isJsonNull()) {
                            appointment.put("slot_date",
                                    slot.get("slot_date").getAsString());
                        }

                        if (slot.has("start_time")
                                && !slot.get("start_time").isJsonNull()) {
                            appointment.put("start_time",
                                    slot.get("start_time").getAsString());
                        }
                    }

                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw e;

                } catch (Exception e) {
                    System.out.println(
                            "Could not load slot details for appointment "
                                    + appointmentId
                    );
                    e.printStackTrace();
                }
            }

            request.setAttribute("appointments", appointments);

            if ("true".equals(request.getParameter("cancelled"))) {
                request.setAttribute("successMessage",
                        "Appointment cancelled successfully.");
            }

            request.getRequestDispatcher("/my-appointments.jsp")
                    .forward(request, response);

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();
            showError(request, response, 503,
                    "This service is temporarily unavailable, please try again.");

        } catch (Exception e) {

            e.printStackTrace();
            showError(request, response, 500,
                    "Unable to load appointments. Please try again.");
        }
    }
}
