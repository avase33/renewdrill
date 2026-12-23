// Copyright 2026 Akhil Vase
// SPDX-License-Identifier: Apache-2.0
// A Java service that uses whatever trust store it is started with.
import java.net.URI;
import java.net.http.*;

public class Billing {
    public static void main(String[] args) {
        try {
            var answer = HttpClient.newHttpClient().send(HttpRequest.newBuilder(URI.create(args[0])).build(), HttpResponse.BodyHandlers.ofString());
            System.exit(answer.statusCode() == 200 ? 0 : 1);
        } catch (Exception e) {
            System.err.println("Error: " + e.getMessage());
            System.exit(1);
        }
    }
}
