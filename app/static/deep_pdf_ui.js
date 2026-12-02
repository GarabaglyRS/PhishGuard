(function () {
    "use strict";

    const MAX_BYTES = 25 * 1024 * 1024;

    const timers = new Set();

    let leaving = false;


    function show(element, visible) {
        if (!element) {
            return;
        }

        element.hidden = !visible;

        element.style.display = visible
            ? ""
            : "none";
    }


    function message(panel, text, error) {
        const element = panel.querySelector(
            "[data-deep-upload-status]"
        );

        if (!element) {
            return;
        }

        element.textContent = text;

        element.style.color = error
            ? "#b42318"
            : "";

        show(element, Boolean(text));
    }


    function schedule(callback, delay) {
        if (leaving) {
            return;
        }

        const id = window.setTimeout(function () {
            timers.delete(id);

            if (!leaving) {
                callback();
            }
        }, delay);

        timers.add(id);
    }


    async function jsonRequest(url, options) {
        const response = await fetch(
            url,
            Object.assign(
                {
                    credentials: "same-origin",
                    headers: {
                        "Accept": "application/json"
                    }
                },
                options || {}
            )
        );

        let data = null;

        try {
            data = await response.json();
        } catch (_) {
            // У ответа нет JSON body.
        }

        if (!response.ok) {
            const detail = data && data.detail;

            throw new Error(
                typeof detail === "string"
                    ? detail
                    : "Не удалось выполнить запрос."
            );
        }

        return data;
    }


    function openJob(data) {
        if (!data || !data.job_id) {
            throw new Error(
                "Сервер не вернул идентификатор задания."
            );
        }

        window.location.assign(
            "/my-checks/" +
            encodeURIComponent(data.job_id) +
            "#deep-analysis"
        );
    }


    function initializePanel(panel) {
        if (
            panel.dataset.deepInitialized
            === "true"
        ) {
            return;
        }

        panel.dataset.deepInitialized = "true";

        const sourceId = panel.dataset.sourceJobId;
        const sourceType = (
            panel.dataset.sourceType
            || "pdf"
        ).toLowerCase();

        const expectedExtension =
            "." + sourceType;

        const sourceLabel =
            sourceType.toUpperCase();

        if (!sourceId) {
            return;
        }

        const loading = panel.querySelector(
            "[data-deep-source-loading]"
        );

        const instant = panel.querySelector(
            "[data-deep-instant]"
        );

        const active = panel.querySelector(
            "[data-deep-active]"
        );

        const activeLink = panel.querySelector(
            "[data-deep-active-link]"
        );

        const fallback = panel.querySelector(
            "[data-deep-fallback]"
        );

        const startButton = panel.querySelector(
            "[data-deep-start-current]"
        );

        const expiry = panel.querySelector(
            "[data-deep-expiry]"
        );

        const form = panel.querySelector(
            "[data-deep-upload-form]"
        );

        const fileInput = form
            ? form.querySelector('input[type="file"]')
            : null;

        const uploadButton = form
            ? form.querySelector('button[type="submit"]')
            : null;

        const sourceUrl =
            "/api/v1/deep/document/" +
            encodeURIComponent(sourceId);

        let busy = false;
        let stopped = false;


        function setBusy(value) {
            busy = value;

            if (startButton) {
                startButton.disabled = value;
            }

            if (uploadButton) {
                uploadButton.disabled = value;
            }
        }


        async function refreshSource() {
            if (stopped || busy) {
                return;
            }

            try {
                const data = await jsonRequest(
                    sourceUrl
                );

                if (stopped) {
                    return;
                }

                const source = data.source || {};

                const activeJob =
                    data.active_deep_job_id;

                show(loading, false);

                show(active, Boolean(activeJob));

                show(
                    instant,
                    !activeJob
                    && Boolean(
                        source.instant_deep_available
                    )
                );

                show(
                    fallback,
                    !activeJob
                    && !source.instant_deep_available
                    && !source.instant_deep_pending
                );

                if (activeJob && activeLink) {
                    activeLink.href =
                        "/my-checks/" +
                        encodeURIComponent(activeJob) +
                        "#deep-analysis";
                }

                if (expiry) {
                    expiry.textContent =
                        source.instant_deep_expires_at
                            ? (
                                "Временная копия доступна до " +
                                new Date(
                                    source.instant_deep_expires_at
                                ).toLocaleTimeString(
                                    "ru-RU",
                                    {
                                        hour: "2-digit",
                                        minute: "2-digit"
                                    }
                                ) +
                                ". После этого потребуется " +
                                "повторная загрузка."
                            )
                            : "";
                }

                if (source.instant_deep_pending) {
                    if (loading) {
                        loading.textContent =
                            "Fast завершает подготовку " +
                            "исходного файла…";
                    }

                    show(loading, true);

                    schedule(refreshSource, 1500);

                } else if (
                    source.instant_deep_available
                    && !activeJob
                ) {
                    schedule(refreshSource, 10000);
                }

            } catch (_) {
                if (loading) {
                    loading.textContent =
                        "Не удалось проверить временный " +
                        "файл. Можно повторно выбрать " +
                        "исходный " + sourceLabel + ".";
                }

                show(loading, true);
                show(instant, false);
                show(fallback, true);
            }
        }


        async function start(rawFile) {
            if (busy) {
                return;
            }

            setBusy(true);

            message(
                panel,
                "Создаётся Deep-задание…",
                false
            );

            try {
                const options = {
                    method: "POST"
                };

                let url =
                    sourceUrl + "/from-fast";

                if (rawFile) {
                    const body = new FormData();

                    body.append(
                        "file",
                        rawFile
                    );

                    options.body = body;
                    url = sourceUrl;
                }

                const data = await jsonRequest(
                    url,
                    options
                );

                openJob(data);

            } catch (error) {
                message(
                    panel,
                    error.message
                    || "Не удалось запустить Deep.",
                    true
                );

                setBusy(false);

                if (!rawFile) {
                    refreshSource();
                }
            }
        }


        if (startButton) {
            startButton.addEventListener(
                "click",
                function () {
                    start(null);
                }
            );
        }


        if (form) {
            form.addEventListener(
                "submit",
                function (event) {
                    event.preventDefault();

                    if (
                        !fileInput
                        || !fileInput.files.length
                    ) {
                        message(
                            panel,
                            "Выберите исходный " + sourceLabel + ".",
                            true
                        );

                        return;
                    }

                    const file =
                        fileInput.files[0];

                    if (
                        file.size > MAX_BYTES
                        || file.size === 0
                    ) {
                        message(
                            panel,
                            "Документ должен быть непустым " +
                            "и не превышать 25 МиБ.",
                            true
                        );

                        return;
                    }

                    if (
                        !file.name.toLowerCase()
                            .endsWith(expectedExtension)
                    ) {
                        message(
                            panel,
                            "Выберите файл " +
                            "с расширением " + expectedExtension + ".",
                            true
                        );

                        return;
                    }

                    start(file);
                }
            );
        }


        refreshSource();

        window.addEventListener(
            "pagehide",
            function () {
                stopped = true;
            },
            { once: true }
        );
    }


    function initializeProgress(run) {
        if (
            run.dataset.deepPolling
            === "true"
        ) {
            return;
        }

        const jobId =
            run.dataset.deepJobId;

        if (!jobId) {
            return;
        }

        run.dataset.deepPolling = "true";

        const stage = run.querySelector(
            "[data-deep-stage]"
        );

        const bar = run.querySelector(
            "[data-deep-progress-bar]"
        );

        const label = run.querySelector(
            "[data-deep-progress-label]"
        );


        async function refresh() {
            if (leaving) {
                return;
            }

            try {
                const data = await jsonRequest(
                    "/api/v1/deep/jobs/" +
                    encodeURIComponent(jobId)
                );

                const progress = Math.max(
                    0,
                    Math.min(
                        100,
                        Number(data.progress) || 0
                    )
                );

                if (stage) {
                    stage.textContent =
                        data.current_stage
                        || "Анализ выполняется";
                }

                if (bar) {
                    bar.style.width =
                        progress + "%";
                }

                if (label) {
                    label.textContent =
                        progress + "%";
                }

                if (
                    data.status === "completed"
                    || data.status === "failed"
                ) {
                    window.location.reload();
                    return;
                }

                schedule(refresh, 2000);

            } catch (_) {
                if (stage) {
                    stage.textContent =
                        "Не удалось обновить прогресс. " +
                        "Результат можно открыть позже " +
                        "в «Моих проверках».";
                }

                schedule(refresh, 5000);
            }
        }


        schedule(refresh, 1000);
    }


    function initialize() {
        // Показываем срок временного хранения
        // рядом с существующей Fast-формой.
        const fastForm = document.querySelector(
            'form[action="/analyze-file"]'
        );

        if (
            fastForm
            && !fastForm.querySelector(
                "[data-deep-handoff-notice]"
            )
        ) {
            const note =
                document.createElement("p");

            note.className =
                "file-analysis-note";

            note.dataset.deepHandoffNotice =
                "true";

            note.textContent =
                "После успешной Fast-проверки " +
                "исходный документ временно сохраняется " +
                "только в памяти сервера, чтобы Deep " +
                "можно было запустить без повторной загрузки. " +
                "В истории исходный файл не хранится. " +
                "Повторно выбрать файл потребуется только " +
                "после перезапуска сервера или если временная " +
                "копия была вытеснена из памяти.";

            fastForm.appendChild(note);
        }

        document.querySelectorAll(
            "[data-deep-panel]"
        ).forEach(initializePanel);

        document.querySelectorAll(
            '[data-deep-run][data-deep-job-status="queued"], ' +
            '[data-deep-run][data-deep-job-status="running"]'
        ).forEach(initializeProgress);
    }


    window.addEventListener(
        "pagehide",
        function () {
            leaving = true;

            timers.forEach(
                window.clearTimeout
            );

            timers.clear();
        },
        { once: true }
    );

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initialize,
            { once: true }
        );
    } else {
        initialize();
    }
})();