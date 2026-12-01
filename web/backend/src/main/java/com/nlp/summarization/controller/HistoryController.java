package com.nlp.summarization.controller;

import com.nlp.summarization.dto.HistoryItem;

import jakarta.servlet.http.HttpSession;

import java.util.ArrayList;
import java.util.List;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/history")
public class HistoryController {

    // Récupérer l'historique
    @GetMapping
    public List<HistoryItem> getHistory(HttpSession session) {

        synchronized (session) {
            @SuppressWarnings("unchecked")
            List<HistoryItem> history =
                (List<HistoryItem>) session.getAttribute("history");

            if (history == null) {
                return new ArrayList<>();
            }

            return new ArrayList<>(history);
        }
    }

    // Supprimer un résumé
    @DeleteMapping("/{id}")
    public void deleteHistoryItem(
            @PathVariable("id") String id,
            HttpSession session
    ) {

        synchronized (session) {
            @SuppressWarnings("unchecked")
            List<HistoryItem> history =
                (List<HistoryItem>) session.getAttribute("history");

            if (history != null) {
                history.removeIf(item -> item.id().equals(id));

                session.setAttribute("history", history);
            }
        }
    }

    // Vider l'historique
    @DeleteMapping
    public void clearHistory(HttpSession session) {

        synchronized (session) {
            session.removeAttribute("history");
        }
    }
}