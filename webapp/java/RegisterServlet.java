
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/register")
public class RegisterServlet extends HttpServlet {

    private final HttpClient client = HttpClient.newHttpClient();

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {

        request.setCharacterEncoding("UTF-8");

       
        String name = request.getParameter("name");
        String email = request.getParameter("email");
        String phone = request.getParameter("phone");
        String password = request.getParameter("password");
        String insurance = request.getParameter("insurance_plan_code");

        try {
           
            JsonObject data = new JsonObject();
            data.addProperty("name", name);
            data.addProperty("email", email);
            data.addProperty("phone", phone);
            data.addProperty("password", password);

            if (insurance != null && !insurance.isBlank()) {
                data.addProperty("insurance_plan_code", insurance);
            }

            
            HttpRequest apiRequest = HttpRequest.newBuilder()
                   .uri(URI.create(AppConfig.PATIENT_SERVICE_URL + "/api/patients/register"))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(data.toString()))
                    .build();

            HttpResponse<String> apiResponse = client.send(
                    apiRequest,
                    HttpResponse.BodyHandlers.ofString()
            );

           
            int status = apiResponse.statusCode();

            if (status == 201) {
                response.sendRedirect("login.jsp");
            } else {
                String message = "Registration failed. Please check your data.";

                try {
                    JsonObject result =
                            JsonParser.parseString(apiResponse.body())
                                      .getAsJsonObject();

                    if (result.has("error")) {
                        JsonObject error = result.getAsJsonObject("error");

                        if (error.has("message")) {
                            message = error.get("message").getAsString();
                        }
                    }
                } catch (Exception ignored) {
                    // Use the default friendly message
                }

                request.setAttribute("errorMessage", message);
                request.getRequestDispatcher("register.jsp")
                       .forward(request, response);
            }

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();

            request.setAttribute("errorMessage",
                "This service is temporarily unavailable, please try again");

            request.getRequestDispatcher("register.jsp")
                   .forward(request, response);

        } catch (Exception e) {
            request.setAttribute("errorMessage",
                "This service is temporarily unavailable, please try again");

            request.getRequestDispatcher("register.jsp")
                   .forward(request, response);
        }
    }
}
