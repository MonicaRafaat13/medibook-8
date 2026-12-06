
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import com.google.gson.*;

@WebServlet("/login")
public class LoginServlet extends HttpServlet {

    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private static final String DOWN_MESSAGE =
            "This service is temporarily unavailable, please try again";

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws IOException {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {

        JsonObject body = new JsonObject();
        body.addProperty("email", request.getParameter("email"));
        body.addProperty("password", request.getParameter("password"));

       
        HttpResponse<String> apiResponse;
        try {
            HttpRequest apiRequest = HttpRequest.newBuilder()
                    .uri(URI.create(AppConfig.PATIENT_SERVICE_URL + "/api/patients/login"))
                    .timeout(Duration.ofSeconds(3))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(body.toString()))
                    .build();
            apiResponse = CLIENT.send(apiRequest, HttpResponse.BodyHandlers.ofString());
        } catch (IOException e) {                  // connection refused / timeout
            showError(request, response, DOWN_MESSAGE);
            return;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(request, response, DOWN_MESSAGE);
            return;
        }

        
        if (apiResponse.statusCode() != 200) {
            showError(request, response, extractErrorMessage(apiResponse));
            return;
        }

        
        int patientId;
        String name;
        try {
            JsonObject result = JsonParser.parseString(apiResponse.body()).getAsJsonObject();
            patientId = result.get("patient_id").getAsInt();
            name = result.get("name").getAsString();
        } catch (RuntimeException e) {
            showError(request, response, "Unexpected reply from the patient service. Please try again.");
            return;
        }

        // 4) fresh session after login
        HttpSession old = request.getSession(false);
        if (old != null) old.invalidate();
        HttpSession session = request.getSession(true);
        session.setAttribute("patient_id", patientId);
        session.setAttribute("patient_name", name);

        response.sendRedirect(request.getContextPath() + "/doctors");
    }

    private String extractErrorMessage(HttpResponse<String> res) {
        try {
            JsonObject err = JsonParser.parseString(res.body())
                    .getAsJsonObject().getAsJsonObject("error");
            if (err != null && err.has("message")) {
                return err.get("message").getAsString();
            }
        } catch (RuntimeException ignored) { }
        return "Something went wrong (error " + res.statusCode() + "). Please try again.";
    }

    private void showError(HttpServletRequest request, HttpServletResponse response, String message)
            throws ServletException, IOException {
        request.setAttribute("errorMessage", message);
        request.setAttribute("backPage", "login.jsp");
        request.getRequestDispatcher("/error.jsp").forward(request, response);
    }
}