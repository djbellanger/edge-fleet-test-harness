package edgefleet;

import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.equalTo;
import static org.hamcrest.Matchers.everyItem;
import static org.hamcrest.Matchers.greaterThanOrEqualTo;
import static org.hamcrest.Matchers.hasKey;
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.restassured.RestAssured;
import io.restassured.http.ContentType;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

/**
 * API tests for the edgefleet mock REST API, written in Java with JUnit 5 and RestAssured.
 *
 * <p>The Python app must be running first (uvicorn edgefleet.api:app). Point the tests at it
 * with the BASE_URL environment variable; the default is http://127.0.0.1:8000.
 *
 * <p>Each test creates any device it changes, with a unique id, so tests do not depend on each
 * other or on the order they run in.
 */
class FleetApiTest {

    @BeforeAll
    static void configure() {
        String env = System.getenv("BASE_URL");
        RestAssured.baseURI = env != null ? env : "http://127.0.0.1:8000";
        RestAssured.enableLoggingOfRequestAndResponseIfValidationFails();
    }

    /** Registers a new simulated device with a unique id and returns that id. */
    private static String addDevice(String type) {
        String id = "java-" + UUID.randomUUID().toString().substring(0, 8);
        given().contentType(ContentType.JSON)
            .body(Map.of("id", id, "name", "Java Test " + type, "type", type, "unit", "Java Lab"))
        .when().post("/devices")
        .then().statusCode(201);
        return id;
    }

    private static int lowBatteryAlertsFor(String deviceId) {
        List<Map<String, Object>> alerts = given().when().post("/fleet/poll")
            .then().statusCode(200).extract().jsonPath().getList("$");
        return (int) alerts.stream()
            .filter(a -> deviceId.equals(a.get("device_id")) && "low_battery".equals(a.get("kind")))
            .count();
    }

    @Test
    @DisplayName("Health endpoint reports ok")
    void healthReportsOk() {
        given().when().get("/health")
        .then().statusCode(200).body("status", equalTo("ok"));
    }

    @Test
    @DisplayName("Sample fleet is loaded and every device has its key fields")
    void sampleFleetIsLoaded() {
        given().when().get("/devices")
        .then().statusCode(200)
            .body("size()", greaterThanOrEqualTo(8))
            .body("$", everyItem(hasKey("status")));
    }

    @Test
    @DisplayName("Unknown device returns 404")
    void unknownDeviceReturns404() {
        given().when().get("/devices/does-not-exist").then().statusCode(404);
    }

    @Test
    @DisplayName("Adding the same device twice returns 409")
    void duplicateDeviceReturns409() {
        String id = addDevice("bed_sensor");
        given().contentType(ContentType.JSON)
            .body(Map.of("id", id, "name", "Duplicate", "type", "bed_sensor", "unit", "Java Lab"))
        .when().post("/devices")
        .then().statusCode(409);
    }

    @ParameterizedTest(name = "rejects {0}")
    @ValueSource(strings = {
        "{\"id\": \"x1\", \"name\": \"Toaster\", \"type\": \"toaster\", \"unit\": \"Lab\"}",
        "{\"id\": \"\", \"name\": \"Empty id\", \"type\": \"bed_sensor\", \"unit\": \"Lab\"}",
        "{\"id\": \"has spaces\", \"name\": \"Bad id\", \"type\": \"bed_sensor\", \"unit\": \"Lab\"}",
        "{\"id\": \"x2\", \"name\": \"Real\", \"type\": \"bed_sensor\", \"unit\": \"Lab\", \"driver\": \"hl7\"}"
    })
    void invalidDevicesAreRejected(String body) {
        given().contentType(ContentType.JSON).body(body)
        .when().post("/devices")
        .then().statusCode(422);
    }

    @Test
    @DisplayName("Low battery raises exactly one alert, then clears when recharged")
    void lowBatteryAlertIsDedupedAndResolves() {
        String id = addDevice("infusion_pump");
        given().contentType(ContentType.JSON).body(Map.of("battery_pct", 10))
            .when().post("/sim/devices/" + id).then().statusCode(200);

        assertEquals(1, lowBatteryAlertsFor(id), "first poll should open one alert");
        assertEquals(1, lowBatteryAlertsFor(id), "second poll must not duplicate it");

        given().contentType(ContentType.JSON).body(Map.of("battery_pct", 100))
            .when().post("/sim/devices/" + id).then().statusCode(200);
        assertEquals(0, lowBatteryAlertsFor(id), "recharging should resolve the alert");
    }

    @Test
    @DisplayName("FHIR view has the Device resource shape")
    void fhirViewHasDeviceShape() {
        given().when().get("/devices/mon-icu-01/fhir")
        .then().statusCode(200)
            .body("resourceType", equalTo("Device"))
            .body("id", equalTo("mon-icu-01"))
            .body("location.display", equalTo("ICU"));
    }
}
