package com.nlp.summarization.dto;

import java.time.LocalDateTime;

public record HistoryItem(
    String id,
    String originalText,
    SummaryResponse response,
    LocalDateTime createdAt
) {
}