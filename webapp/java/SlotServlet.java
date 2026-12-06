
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

@WebServlet("/slots")
public class SlotServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newHttpClient();
    private final Gson gson = new Gson();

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
            String doctorId = request.getParameter("doctor_id");

            if (doctorId == null || doctorId.isBlank()) {
                response.sendRedirect("doctors");
                return;
            }

           
            HttpRequest doctorRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId))
                .GET()
                .build();

            HttpResponse<String> doctorResponse = client.send(
                doctorRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            if (doctorResponse.statusCode() != 200) {
                showError(request, response);
                return;
            }

            JsonElement doctorResult =
                JsonParser.parseString(doctorResponse.body());

            if (doctorResult.isJsonObject()
                    && doctorResult.getAsJsonObject().has("doctor")) {
                doctorResult = doctorResult.getAsJsonObject().get("doctor");
            }

            Map<String, Object> doctor =
                gson.fromJson(doctorResult,
                    new TypeToken<Map<String, Object>>() {}.getType());

            
            HttpRequest slotsRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.DOCTOR_SERVICE_URL + "/api/doctors/"+ doctorId + "/slots"))
                .GET()
                .build();

            HttpResponse<String> slotsResponse = client.send(
                slotsRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            if (slotsResponse.statusCode() != 200) {
                showError(request, response);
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
            showError(request, response);

        } catch (Exception e) {
            showError(request, response);
        }
    }

    private void showError(HttpServletRequest request,
                           HttpServletResponse response)
            throws ServletException, IOException {

        request.setAttribute(
            "errorMessage",
            "This service is temporarily unavailable, please try again"
        );

        response.sendError(
            HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
            "Doctor Service request failed"
        );
    }
}
