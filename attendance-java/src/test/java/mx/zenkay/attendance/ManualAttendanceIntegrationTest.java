package mx.zenkay.attendance;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import javax.sql.DataSource;
import jakarta.servlet.http.Cookie;

import com.fasterxml.jackson.databind.JsonNode;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@EnabledIfEnvironmentVariable(named = "ATTENDANCE_TEST_JDBC_URL", matches = ".+")
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ManualAttendanceIntegrationTest {
    private static final String SCHEMA = "attendance_test_" + UUID.randomUUID().toString().replace("-", "");
    private static final String SCHOOL = "plantel-pruebas";
    private static final String ROUTE = "/api/manual-attendance";
    private static HttpServer sessions;

    @Autowired private DataSource dataSource;
    @Autowired private JdbcClient db;
    @Autowired private TestRestTemplate http;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        var jdbcUrl = System.getenv("ATTENDANCE_TEST_JDBC_URL");
        registry.add("spring.datasource.url", () -> jdbcUrl + (jdbcUrl.contains("?") ? "&" : "?") + "currentSchema=" + SCHEMA);
        registry.add("spring.datasource.username", () -> System.getenv().getOrDefault("ATTENDANCE_TEST_DB_USER", "postgres"));
        registry.add("spring.datasource.password", () -> System.getenv().getOrDefault("ATTENDANCE_TEST_DB_PASSWORD", ""));
        registry.add("zenkay.school-id", () -> SCHOOL);
        sessions = startSessionStub();
        registry.add("zenkay.auth-api", () -> "http://127.0.0.1:" + sessions.getAddress().getPort());
    }

    @BeforeAll
    void prepareSchema() {
        db.sql("CREATE SCHEMA " + SCHEMA).update();
        new ResourceDatabasePopulator(new FileSystemResource("../docs/schema_postgres.sql")).execute(dataSource);
        db.sql("INSERT INTO students (id, school_id, nombre, correo_tutor) VALUES (?, ?, ?, ?)")
                .params("student-1", SCHOOL, "Estudiante de prueba", "tutor@example.test").update();
    }

    @AfterAll
    void cleanUp() {
        sessions.stop(0);
        db.sql("DROP SCHEMA IF EXISTS " + SCHEMA + " CASCADE").update();
    }

    @Test
    void concurrentRetryCreatesOneMovementAndOneNotification() {
        var key = UUID.randomUUID();
        var first = CompletableFuture.supplyAsync(() -> register("staff", key, "entrada"));
        var second = CompletableFuture.supplyAsync(() -> register("staff", key, "entrada"));
        var a = first.join();
        var b = second.join();

        assertThat(a.getStatusCode().value()).isIn(200, 201);
        assertThat(b.getStatusCode().value()).isEqualTo(a.getStatusCode().value() == 201 ? 200 : 201);
        assertThat(id(a)).isEqualTo(id(b));
        assertThat(a.getBody().path("attendance").path("localDate").asText()).matches("\\d{4}-\\d{2}-\\d{2}");
        assertThat(count("SELECT count(*) FROM attendance WHERE id = ?", id(a))).isEqualTo(1);
        assertThat(count("SELECT count(*) FROM email_outbox WHERE id = ?", id(a))).isEqualTo(1);
        assertThat(register("staff", key, "salida").getStatusCode().value()).isEqualTo(409);
        assertThat(id(register("staff", UUID.randomUUID(), "entrada"))).isNotEqualTo(id(a));
    }

    @Test
    void onlyAdminCanVoidAndOriginalMovementRemains() {
        assertThat(register("denied", UUID.randomUUID(), "entrada").getStatusCode().value()).isEqualTo(403);
        var id = id(register("staff", UUID.randomUUID(), "salida"));
        assertThat(voidMovement("staff", id).getStatusCode().value()).isEqualTo(403);
        assertThat(voidMovement("admin", id).getStatusCode().value()).isEqualTo(200);
        assertThat(voidMovement("admin", id).getStatusCode().value()).isEqualTo(200);
        assertThat(count("SELECT count(*) FROM attendance WHERE id = ? AND type = 'salida' AND voided AND voided_by = 'admin'", id))
                .isEqualTo(1);
        assertThat(count("SELECT count(*) FROM email_outbox WHERE id = ? AND status = 'cancelled'", id)).isEqualTo(1);
    }

    @Test
    void localCookieIsVerifiedThroughFlaskContractAndRequiresLocalOrigin() {
        var access = new AttendanceAccess("http://127.0.0.1:" + sessions.getAddress().getPort(), SCHOOL, true, "https://zenkay.home.arpa");
        var request = new MockHttpServletRequest();
        request.setCookies(new Cookie("zenkay_local", "x".repeat(43)));
        assertThatThrownBy(() -> access.require(request, false)).isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("403");
        request.addHeader(HttpHeaders.ORIGIN, "https://zenkay.home.arpa");
        assertThat(access.require(request, false).uid()).isEqualTo("local-staff");
        assertThatThrownBy(() -> access.require(request, true)).isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("403");
    }

    private ResponseEntity<JsonNode> register(String token, UUID key, String kind) {
        var headers = headers(token);
        headers.set("Idempotency-Key", key.toString());
        return http.postForEntity(ROUTE, new HttpEntity<>(Map.of("studentId", "student-1", "type", kind), headers), JsonNode.class);
    }

    private ResponseEntity<JsonNode> voidMovement(String token, String id) {
        return http.postForEntity(ROUTE + "/" + id + "/void",
                new HttpEntity<>(Map.of("reason", "Corrección de prueba"), headers(token)), JsonNode.class);
    }

    private HttpHeaders headers(String token) {
        var headers = new HttpHeaders();
        headers.setBearerAuth(token);
        return headers;
    }

    private String id(ResponseEntity<JsonNode> response) {
        assertThat(response.getStatusCode().is2xxSuccessful()).as("%s", response.getBody()).isTrue();
        return response.getBody().path("attendance").path("id").asText();
    }

    private long count(String sql, String id) {
        return db.sql(sql).param(id).query(Long.class).single();
    }

    private static HttpServer startSessionStub() {
        try {
            var httpServer = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            httpServer.createContext("/api/me", request -> {
                String token = request.getRequestHeaders().getFirst(HttpHeaders.AUTHORIZATION);
                String cookie = request.getRequestHeaders().getFirst(HttpHeaders.COOKIE);
                String profile = ("zenkay_local=" + "x".repeat(43)).equals(cookie)
                        ? "{\"uid\":\"local-staff\",\"role\":\"staff\",\"allowed\":true}"
                        : switch (token == null ? "" : token) {
                    case "Bearer staff" -> "{\"uid\":\"staff\",\"role\":\"staff\",\"allowed\":true}";
                    case "Bearer admin" -> "{\"uid\":\"admin\",\"role\":\"admin\",\"allowed\":true}";
                    default -> "{\"uid\":\"denied\",\"role\":null,\"allowed\":false}";
                };
                byte[] json = ("{\"schoolId\":\"" + SCHOOL + "\"," + profile.substring(1)).getBytes(StandardCharsets.UTF_8);
                request.getResponseHeaders().set("Content-Type", "application/json");
                request.sendResponseHeaders(200, json.length);
                try (var body = request.getResponseBody()) {
                    body.write(json);
                }
            });
            httpServer.start();
            return httpServer;
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }
}
