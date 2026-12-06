
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.util.List;
import java.util.Map;
import java.lang.reflect.Type;

import com.google.gson.*;
import com.google.gson.reflect.TypeToken;

@WebServlet("/doctors")
public class DoctorServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        HttpSession session = request.getSession(false);

        if (session == null || session.getAttribute("patient_id") == null) {
            response.sendRedirect("login.jsp");
            return;
        }

        try {
            String specialty = request.getParameter("specialty");

            String url = AppConfig.DOCTOR_SERVICE_URL + "/api/doctors";

            if (specialty != null && !specialty.isBlank()) {
                url += "?specialty=" + java.net.URLEncoder.encode(
                    specialty,
                    java.nio.charset.StandardCharsets.UTF_8
                );
            }

            HttpClient client = HttpClient.newHttpClient();

            HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .GET()
                .build();

            HttpResponse<String> apiResponse = client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            if (apiResponse.statusCode() == 200) {

                JsonElement result =
                    JsonParser.parseString(apiResponse.body());

                JsonArray doctorsArray;

                if (result.isJsonArray()) {
                    doctorsArray = result.getAsJsonArray();
                } else {
                    doctorsArray = result.getAsJsonObject()
                        .getAsJsonArray("doctors");
                }

                Type listType =
                    new TypeToken<List<Map<String, Object>>>() {}.getType();

                List<Map<String, Object>> doctors =
                    new Gson().fromJson(doctorsArray, listType);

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

            } else {
                showError(request, response);
            }

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(request, response);

        } catch (Exception e) {
            showError(request, response);
        }
    }

    private void showError(HttpServletRequest request,
                           HttpServletResponse response)
            throws ServletException, IOException {

        response.sendError(
            HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
            "Doctor Service request failed"
        );
    }
}
