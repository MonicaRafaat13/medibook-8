
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;

import java.io.IOException;
import java.net.URI;
import java.net.http.*;

import com.google.gson.*;

@WebServlet("/book")
public class BookServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newHttpClient();

    // Convert IDs like 3 or 3.0 to integer
    private int parseId(String value) {
        return (int) Double.parseDouble(value.trim());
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
            Number patientId =
                (Number) session.getAttribute("patient_id");

            String doctorId = request.getParameter("doctor_id");
            String slotId = request.getParameter("slot_id");
            String reason = request.getParameter("reason");

            if (doctorId == null || doctorId.isBlank()
                    || slotId == null || slotId.isBlank()
                    || reason == null || reason.isBlank()) {

                response.sendError(
                    HttpServletResponse.SC_BAD_REQUEST,
                    "Doctor ID, Slot ID or Reason is missing."
                );
                return;
            }

            int doctorIdNumber = parseId(doctorId);
            int slotIdNumber = parseId(slotId);

            JsonObject body = new JsonObject();

            body.addProperty("patient_id", patientId.intValue());
            body.addProperty("doctor_id", doctorIdNumber);
            body.addProperty("slot_id", slotIdNumber);
            body.addProperty("reason", reason);

            HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                    AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments/book"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body.toString()))
                .build();

            HttpResponse<String> apiResponse = client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString()
            );

            if (apiResponse.statusCode() == 201
                    || apiResponse.statusCode() == 200) {

                JsonObject result = JsonParser.parseString(
                    apiResponse.body()
                ).getAsJsonObject();

                request.setAttribute("appointment", result);

                request.getRequestDispatcher("confirmation.jsp")
                    .forward(request, response);

            } else {

                response.setContentType("text/plain;charset=UTF-8");

                response.getWriter().println(
                    "Booking Status: " + apiResponse.statusCode()
                );

                response.getWriter().println(
                    "Booking Response: " + apiResponse.body()
                );
            }

        } catch (InterruptedException e) {

            Thread.currentThread().interrupt();
            e.printStackTrace();

            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().println(
                "Request interrupted: " + e.getMessage()
            );

        } catch (Exception e) {

            e.printStackTrace();

            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().println(
                "Error: " + e.getMessage()
            );
        }
    }
}
