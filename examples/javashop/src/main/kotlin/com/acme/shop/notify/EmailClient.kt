package com.acme.shop.notify

import org.springframework.stereotype.Component
import org.springframework.web.client.RestClient

/** Sends one templated email through the mail provider's HTTP API. */
@Component
class EmailClient(private val http: RestClient) {

    data class Result(val accepted: Boolean, val permanent: Boolean)

    fun send(to: String, template: String, vars: Map<String, String>): Result {
        val body = mapOf("to" to to, "template" to template, "vars" to vars)
        val status = http.post()
            .uri("/v1/send")
            .body(body)
            .retrieve()
            .toBodilessEntity()
            .statusCode
        return Result(accepted = status.is2xxSuccessful, permanent = status.value() in 400..499)
    }
}
