package com.nlp.summarization.controller;

import com.nlp.summarization.dto.SummaryRequest;
import com.nlp.summarization.dto.SummaryResponse;
import com.nlp.summarization.dto.HistoryItem;
import com.nlp.summarization.service.SummaryService;

import jakarta.validation.Valid;
import jakarta.servlet.http.HttpSession;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.time.LocalDateTime;

import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@RestController
@RequestMapping("/api")
public class SummaryController {

    private final SummaryService summaryService;

    public SummaryController(SummaryService summaryService) {
        this.summaryService = summaryService;
    }

    @PostMapping("/summarize")
    public SummaryResponse summarize(
            @Valid @RequestBody SummaryRequest request,
            HttpSession session
    ) {

        // Générer le résumé
        SummaryResponse response = summaryService.summarize(request);

        // Créer un élément d'historique
        HistoryItem item = new HistoryItem(
                UUID.randomUUID().toString(),
                request.text(),
                response,
                LocalDateTime.now()
        );

        // Récupérer l'historique de la session
        synchronized (session) {
            @SuppressWarnings("unchecked")
            List<HistoryItem> history =
                    (List<HistoryItem>) session.getAttribute("history");

            // Initialiser l'historique s'il n'existe pas
            if (history == null) {
                history = new ArrayList<>();
            }

            // Ajouter le nouveau résumé
            history.add(0, item);

            // Sauvegarder l'historique dans la session
            session.setAttribute("history", history);
        }

        return response;
    }
}