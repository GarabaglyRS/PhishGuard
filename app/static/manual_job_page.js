(function () {

    const cards =
        document.querySelectorAll(
            "[data-manual-job]"
        );


    if (!cards.length) {
        return;
    }


    cards.forEach(
        function (card) {

            const jobId =
                card.dataset.jobId;

            const initialStatus =
                card.dataset.jobStatus;


            if (
                !jobId
                ||
                ![
                    "queued",
                    "running"
                ].includes(
                    initialStatus
                )
            ) {
                return;
            }


            const stage =
                card.querySelector(
                    "[data-manual-job-stage]"
                );


            const label =
                card.querySelector(
                    "[data-manual-job-progress-label]"
                );


            const bar =
                card.querySelector(
                    "[data-manual-job-progress-bar]"
                );


            async function refresh() {

                try {

                    const response =
                        await fetch(
                            (
                                "/api/v1/my-checks/"
                                + encodeURIComponent(
                                    jobId
                                )
                            ),
                            {
                                credentials:
                                    "same-origin"
                            }
                        );


                    if (!response.ok) {

                        window.setTimeout(
                            refresh,
                            2500
                        );

                        return;
                    }


                    const data =
                        await response.json();


                    const progress =
                        Math.max(
                            0,
                            Math.min(
                                100,
                                Number(
                                    data.progress
                                )
                                || 0
                            )
                        );


                    if (label) {

                        label.textContent =
                            progress + "%";

                    }


                    if (bar) {

                        bar.style.width =
                            progress + "%";

                    }


                    if (stage) {

                        stage.textContent =
                            data.current_stage
                            || (
                                data.status
                                === "queued"
                                    ? "Проверка ожидает выполнения"
                                    : "Анализ выполняется"
                            );

                    }


                    if (
                        data.status === "completed"
                        ||
                        data.status === "failed"
                    ) {

                        /*
                         * Перезагружаем ТУ ЖЕ
                         * Email/File страницу.
                         *
                         * Не переходим
                         * в /my-checks.
                         */
                        window.location.reload();

                        return;
                    }


                    window.setTimeout(
                        refresh,
                        1500
                    );

                }

                catch (_) {

                    window.setTimeout(
                        refresh,
                        3000
                    );

                }

            }


            window.setTimeout(
                refresh,
                900
            );

        }
    );

})();