package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * Local AutoPort log diagnosis and consent-gated AI planning.
 *
 * Runs in :autoport, separate from the game's Vulkan host and the normal pack service.
 * The APK's embedded CPython and tools.zip provide the exact same scripts as desktop.
 * This screen never applies model patches or rebuilds a game.
 */
public final class AutoPortActivity extends Activity {
    private static final int PICK_LOG = 41;
    private final android.os.Handler ui = new android.os.Handler(android.os.Looper.getMainLooper());
    private File selectedLog;
    private EditText stage;
    private TextView picked, result, status;
    private android.widget.Button diagnose, plan;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        android.widget.FrameLayout frame = new android.widget.FrameLayout(this);
        frame.setBackgroundColor(Ui.col(this, R.color.bn_bg));
        setContentView(frame);
        LinearLayout page = Ui.page(this, frame, 640);
        page.addView(Ui.header(this, Ui.back(this, v -> finish()), "AutoPort assistant", "Build-log diagnosis", null));
        LinearLayout card = Ui.add(page, Ui.card(this), 16);
        Ui.add(card, Ui.heading(this, "Choose a build log"), 2);
        Ui.add(card, Ui.body(this, "The log is analyzed on this phone first. Local diagnosis does not send data anywhere."), 8);
        picked = Ui.small(this, "No log selected");
        Ui.add(card, picked, 8);
        Ui.add(card, Ui.button(this, "Choose log file", Ui.Kind.TONAL, v -> pickLog()), 8, Ui.wrap());
        Ui.add(page, Ui.section(this, "Build stage"), Ui.SECTION_GAP);
        stage = new EditText(this);
        stage.setSingleLine(true);
        stage.setText("unknown");
        stage.setHint("e.g. shader, rewrite, runtime");
        Ui.add(page, stage, 4);
        diagnose = Ui.button(this, "Diagnose locally", Ui.Kind.PRIMARY, v -> diagnose());
        Ui.add(page, diagnose, 12, Ui.wrap());
        status = Ui.small(this, "Ready");
        Ui.add(page, status, 8);
        result = Ui.body(this, "");
        result.setTextIsSelectable(true);
        LinearLayout report = Ui.add(page, Ui.card(this), 12);
        report.addView(result);
        Ui.add(page, Ui.section(this, "AI repair plan"), Ui.SECTION_GAP);
        LinearLayout ai = Ui.add(page, Ui.card(this), 8);
        Ui.add(ai, Ui.body(this, "Optional: send the sanitized log excerpt and selected source context to OpenAI for a proposed patch. Your API key is used only in this process and is not saved. This screen previews the proposal; it does not apply code changes."), 8);
        plan = Ui.button(this, "Create AI plan (requires consent)", Ui.Kind.TONAL, v -> askAiConsent());
        Ui.add(ai, plan, 8, Ui.wrap());
        plan.setEnabled(false);
    }

    private void pickLog() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.setType("text/*");
        i.addCategory(Intent.CATEGORY_OPENABLE);
        startActivityForResult(i, PICK_LOG);
    }

    @Override protected void onActivityResult(int request, int resultCode, Intent data) {
        super.onActivityResult(request, resultCode, data);
        if (request != PICK_LOG || resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        try {
            File dir = new File(getFilesDir(), "autoport");
            if (!dir.isDirectory() && !dir.mkdirs()) throw new java.io.IOException("Cannot create AutoPort folder");
            File out = new File(dir, "selected-build.log");
            try (InputStream in = getContentResolver().openInputStream(uri);
                 FileOutputStream stream = new FileOutputStream(out)) {
                if (in == null) throw new java.io.IOException("Cannot open selected log");
                byte[] buffer = new byte[8192];
                int n;
                long total = 0;
                while ((n = in.read(buffer)) >= 0) {
                    total += n;
                    if (total > 24L * 1024 * 1024) throw new java.io.IOException("Log is larger than 24 MiB");
                    stream.write(buffer, 0, n);
                }
            }
            selectedLog = out;
            picked.setText(out.getName() + " · " + android.text.format.Formatter.formatShortFileSize(this, out.length()));
            plan.setEnabled(true);
            result.setText("");
            status.setText("Log ready for local analysis");
        } catch (Exception e) {
            Toast.makeText(this, "Could not read log: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private static String readText(File file) throws java.io.IOException {
        try (InputStream in = new FileInputStream(file);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
            return new String(out.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    private static void writeText(File file, String value) throws java.io.IOException {
        try (FileOutputStream out = new FileOutputStream(file)) {
            out.write(value.getBytes(StandardCharsets.UTF_8));
        }
    }

    private File workDir() {
        File d = new File(getFilesDir(), "autoport");
        if (!d.isDirectory() && !d.mkdirs()) throw new IllegalStateException("Cannot create AutoPort work folder");
        return d;
    }

    private void runTool(String tool, String[] args, File output, Runnable done) {
        if (selectedLog == null || !selectedLog.isFile()) {
            Toast.makeText(this, "Choose a build log first", Toast.LENGTH_SHORT).show();
            return;
        }
        diagnose.setEnabled(false);
        plan.setEnabled(false);
        status.setText("Running on-device Python tools…");
        new Thread(() -> {
            int rc;
            try {
                PackNative.context(getApplicationContext());
                if (output.exists()) Files.delete(output.toPath());
                rc = PackNative.packRun(tool, args, output.getPath());
            } catch (Throwable e) {
                rc = 1;
                try { writeText(output, e.toString()); } catch (Exception ignored) {}
            }
            final int code = rc;
            ui.post(() -> {
                diagnose.setEnabled(true);
                plan.setEnabled(selectedLog != null);
                status.setText(code == 0 ? "Finished" : "Tool failed · exit " + code);
                if (done != null) done.run();
            });
        }, "autoport-tool").start();
    }

    private void diagnose() {
        if (selectedLog == null) return;
        File output = new File(workDir(), "diagnosis.json");
        String where = stage.getText().toString().trim();
        if (where.isEmpty()) where = "unknown";
        final String stageName = where;
        runTool("scripts/autoport_diagnose.py",
                new String[]{selectedLog.getPath(), "--stage", stageName, "--json"},
                output, () -> {
                    try {
                        JSONObject j = new JSONObject(readText(output));
                        StringBuilder b = new StringBuilder("Classification: ")
                                .append(j.optString("classification", "unclassified"));
                        org.json.JSONArray matches = j.optJSONArray("matches");
                        if (matches != null) for (int i = 0; i < matches.length(); i++) {
                            JSONObject m = matches.getJSONObject(i);
                            b.append("\n\n").append(m.optString("code")).append(" · ")
                                    .append(m.optString("area")).append("\n")
                                    .append(m.optString("next_action"));
                            org.json.JSONArray evidence = m.optJSONArray("evidence");
                            if (evidence != null) for (int k = 0; k < evidence.length(); k++)
                                b.append("\n• ").append(evidence.optString(k));
                        }
                        result.setText(b.toString());
                    } catch (Exception e) {
                        result.setText("Could not read diagnosis output: " + e.getMessage());
                    }
                });
    }

    private void askAiConsent() {
        if (selectedLog == null) return;
        File request = new File(workDir(), "repair-request.json");
        File output = new File(workDir(), "ai-plan-output.log");
        File log = selectedLog;
        String stageText = stage.getText().toString().trim();
        final String where = stageText.isEmpty() ? "unknown" : stageText;
        diagnose.setEnabled(false);
        plan.setEnabled(false);
        status.setText("Preparing sanitized request locally — nothing is sent yet…");
        new Thread(() -> {
            int rc = 1;
            String preview = "";
            String error = "";
            try {
                PackNative.context(getApplicationContext());
                rc = PackNative.packRun("scripts/autoport_ai.py",
                        new String[]{"prepare", log.getPath(), "--stage", where, "--output", request.getPath()},
                        output.getPath());
                if (rc == 0) {
                    preview = readText(request);
                    if (preview.length() > 24000) preview = preview.substring(0, 24000) + "\n… preview truncated; the full bounded request remains in app-private storage.";
                } else if (output.isFile()) error = readText(output);
            } catch (Throwable e) {
                error = e.toString();
                rc = 1;
            }
            final int exit = rc;
            final String safePreview = preview;
            final String detail = error;
            ui.post(() -> {
                diagnose.setEnabled(true);
                plan.setEnabled(false);
                if (exit != 0 || !request.isFile()) {
                    plan.setEnabled(selectedLog != null);
                    status.setText("Local request preparation failed · exit " + exit);
                    result.setText(detail.isEmpty() ? "No request was produced." : detail);
                    return;
                }
                status.setText("Sanitized request prepared locally · not sent");
                showRequestReview(request, safePreview);
            });
        }, "autoport-ai-prepare").start();
    }

    private void showRequestReview(File request, String previewText) {
        TextView preview = Ui.body(this, previewText);
        preview.setTextIsSelectable(true);
        preview.setTextSize(12);
        preview.setPadding(Ui.dp(this, 12), Ui.dp(this, 8), Ui.dp(this, 12), Ui.dp(this, 8));
        android.widget.ScrollView scroll = new android.widget.ScrollView(this);
        scroll.addView(preview);
        new AlertDialog.Builder(this).setTitle("Review sanitized AI request")
                .setMessage("Review the exact redacted request below. Nothing has been sent to a provider.")
                .setView(scroll)
                .setNegativeButton("Cancel", (d, which) -> {
                    plan.setEnabled(selectedLog != null);
                    status.setText("AI request kept locally · not sent");
                })
                .setPositiveButton("Continue", (d, which) -> showAiConsent(request))
                .show();
    }

    private void showAiConsent(File request) {
        if (!request.isFile()) {
            plan.setEnabled(selectedLog != null);
            Toast.makeText(this, "The prepared request is no longer available", Toast.LENGTH_LONG).show();
            return;
        }
        LinearLayout fields = new LinearLayout(this);
        fields.setOrientation(LinearLayout.VERTICAL);
        fields.setPadding(Ui.dp(this, 18), Ui.dp(this, 8), Ui.dp(this, 18), 0);
        EditText model = new EditText(this);
        model.setSingleLine(true);
        model.setHint("OpenAI API model ID");
        fields.addView(model);
        EditText key = new EditText(this);
        key.setSingleLine(true);
        key.setHint("OpenAI API key (not saved)");
        key.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        fields.addView(key);
        new AlertDialog.Builder(this).setTitle("Send reviewed request to OpenAI?")
                .setMessage("By tapping Send to OpenAI, you agree to transmit the reviewed sanitized request. The API key is used only for this request and is not saved.")
                .setView(fields)
                .setNegativeButton("Cancel", (d, which) -> {
                    plan.setEnabled(selectedLog != null);
                    status.setText("AI request kept locally · not sent");
                })
                .setPositiveButton("Send to OpenAI", (d, which) -> {
                    String apiKey = key.getText().toString().trim();
                    String modelId = model.getText().toString().trim();
                    if (apiKey.isEmpty() || modelId.isEmpty()) {
                        plan.setEnabled(selectedLog != null);
                        Toast.makeText(this, "Enter both the API key and model ID", Toast.LENGTH_LONG).show();
                        return;
                    }
                    createPlan(request, apiKey, modelId);
                    key.setText("");
                }).show();
    }

    private void createPlan(File request, String apiKey, String modelId) {
        File response = new File(workDir(), "repair-response.json");
        File output = new File(workDir(), "ai-plan-output.log");
        diagnose.setEnabled(false);
        plan.setEnabled(false);
        status.setText("Sending reviewed sanitized request to OpenAI…");
        new Thread(() -> {
            int rc = 1;
            String message = "";
            try {
                PackNative.context(getApplicationContext());
                PackEngine.setenv("OPENAI_API_KEY", apiKey);
                PackEngine.setenv("AUTOPORT_AI_MODEL", modelId);
                rc = PackNative.packRun("scripts/autoport_ai.py",
                        new String[]{"plan", request.getPath(), "--output", response.getPath(),
                                "--model", modelId, "--consent-send"},
                        output.getPath());
                if (response.isFile()) {
                    JSONObject j = new JSONObject(readText(response));
                    message = "AI summary: " + j.optString("summary", "No summary")
                            + "\n\nPatch proposed: " + !j.optString("patch", "").trim().isEmpty()
                            + "\n\nSafety: proposal only. No patch was applied and no game was rebuilt.";
                } else if (output.isFile()) message = readText(output);
            } catch (Throwable e) {
                message = e.toString();
                rc = 1;
            } finally {
                try { PackEngine.setenv("OPENAI_API_KEY", ""); } catch (Throwable ignored) {}
                try { PackEngine.setenv("AUTOPORT_AI_MODEL", ""); } catch (Throwable ignored) {}
            }
            final int exit = rc;
            final String report = message;
            ui.post(() -> {
                diagnose.setEnabled(true);
                plan.setEnabled(selectedLog != null);
                status.setText(exit == 0 ? "AI plan received" : "AI plan failed · exit " + exit);
                result.setText(report.isEmpty() ? "No AI response was produced." : report);
            });
        }, "autoport-ai-plan").start();
    }
}
