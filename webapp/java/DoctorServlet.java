

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.ConnectException;
import java.net.http.*;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import java.util.List;
import java.util.Map;
import java.lang.reflect.Type;

import com.google.gson.*;
import com.google.gson.reflect.TypeToken;

@WebServlet("/doctors")
public class DoctorServlet extends HttpServlet {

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
        request.setAttribute("backPage", "doctors");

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

        return "Unable to load doctors. Please try again.";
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
            String specialty = request.getParameter("specialty");

            String url = AppConfig.DOCTOR_SERVICE_URL
                    + "/api/doctors";

            if (specialty != null && !specialty.isBlank()) {

                url += "?specialty=" + URLEncoder.encode(
                    specialty,
                    StandardCharsets.UTF_8
                );
            }

            // Call Doctor Service
            HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> apiResponse = client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            // Check HTTP status
            if (apiResponse.statusCode() < 200 ||
                    apiResponse.statusCode() >= 300) {

                showError(request, response,
                    apiResponse.statusCode(),
                    getServiceMessage(apiResponse.body()));
                return;
            }

            JsonElement result =
                JsonParser.parseString(apiResponse.body());

            JsonArray doctorsArray;

            if (result.isJsonArray()) {

                doctorsArray = result.getAsJsonArray();

            } else if (result.isJsonObject()
                    && result.getAsJsonObject().has("doctors")
                    && result.getAsJsonObject().get("doctors").isJsonArray()) {

                doctorsArray = result.getAsJsonObject()
                    .getAsJsonArray("doctors");

            } else {

                showError(request, response, 502,
                    "Unexpected reply from the doctor service. Please try again.");
                return;
            }

            Type listType =
                new TypeToken<List<Map<String, Object>>>() {}.getType();

            List<Map<String, Object>> doctors =
                gson.fromJson(doctorsArray, listType);

            // Convert doctor_id from 1.0 to 1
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

            request.getRequestDispatcher("index.jsp")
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
                    "Unable to load doctors. Please try again.");
            }
        }
    }
}
