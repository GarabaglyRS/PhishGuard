(function () {

    if (
        window.location.pathname
        !== "/security/events"
    ) {
        return;
    }


    function clean(
        value
    ) {

        return (
            value
            || ""
        )
        .replace(
            /\s+/g,
            " "
        )
        .trim();

    }


    function lower(
        value
    ) {

        return clean(
            value
        )
        .toLowerCase();

    }


    /* =====================================================
       BRAND

       Только presentation.
       ===================================================== */

    const brandTitle =
        document.querySelector(
            ".admin-brand__title"
        );


    const brandSubtitle =
        document.querySelector(
            ".admin-brand__subtitle"
        );


    if (brandTitle) {

        brandTitle.textContent =
            "PhishGuard Security";

    }


    if (brandSubtitle) {

        brandSubtitle.textContent =
            "Автоматический контур анализа";

    }


    /* =====================================================
       FRIENDLY COMPONENT NAMES
       ===================================================== */

    const labelTranslations = {

        "email fast risk":
            "Риск письма",

        "email analysis risk":
            "Риск письма",

        "attachment risk":
            "Риск вложений",

        "routing score":
            "Routing: оценка",

        "routing decision":
            "Routing: решение",

        "text fast phishing risk":
            "Fast-риск текста",

        "pdf attachment fast":
            "Fast-риск документа",

        "document attachment fast":
            "Fast-риск документа",

        "auto deep":
            "Автоматический Deep",

        "document auto deep":
            "Deep по вложениям",

        "deep result":
            "Результат Deep",

        "decision policy":
            "Итоговое решение"

    };


    const labelHelp = {

        "Routing: оценка":
            (
                "Routing определяет, нужно ли "
                + "передавать событие на тяжёлый анализ. "
                + "Этот балл не является phishing risk."
            ),

        "Routing: решение":
            (
                "Решение первого уровня: "
                + "остановить обработку или "
                + "запустить Fast Analysis."
            ),

        "Fast-риск текста":
            (
                "Основная быстрая оценка "
                + "фишингового риска сообщения."
            ),

        "Fast-риск документа":
            (
                "Быстрая проверка структуры, "
                + "текста и URL вложенного документа."
            ),

        "Автоматический Deep":
            (
                "Deep запускается избирательно, "
                + "когда Fast-сигналов недостаточно "
                + "для уверенного решения."
            ),

        "Deep по вложениям":
            (
                "Количество документов письма, "
                + "переданных на автоматический Deep."
            ),

        "Результат Deep":
            (
                "Результат углублённого NLP. "
                + "Он не складывается арифметически "
                + "с Fast score."
            ),

        "Итоговое решение":
            (
                "Финальный результат Decision Policy "
                + "после доступных Fast и Deep сигналов."
            )

    };


    document
        .querySelectorAll(
            ".security-result-box__label"
        )
        .forEach(
            function (label) {

                const source =
                    lower(
                        label.textContent
                    );


                if (
                    labelTranslations[
                        source
                    ]
                ) {

                    label.textContent =
                        labelTranslations[
                            source
                        ];

                }


                const translated =
                    clean(
                        label.textContent
                    );


                if (
                    labelHelp[
                        translated
                    ]
                ) {

                    label.title =
                        labelHelp[
                            translated
                        ];

                    label.classList.add(
                        "security-help-label"
                    );

                }

            }
        );


    /* =====================================================
       EVENT CLASSIFICATION
       ===================================================== */

    const cards =
        Array.from(
            document.querySelectorAll(
                ".security-event-card"
            )
        );


    function findResultBox(
        card,
        wantedLabels
    ) {

        const wanted =
            wantedLabels.map(
                function (item) {

                    return lower(
                        item
                    );

                }
            );


        return (
            Array.from(
                card.querySelectorAll(
                    ".security-result-box"
                )
            )
            .find(
                function (box) {

                    const label =
                        box.querySelector(
                            ".security-result-box__label"
                        );


                    if (!label) {
                        return false;
                    }


                    return wanted.includes(
                        lower(
                            label.textContent
                        )
                    );

                }
            )
            || null
        );

    }


    function classifyEvent(
        card
    ) {

        const decisionBox =
            findResultBox(
                card,
                [
                    "Итоговое решение",
                    "Decision Policy"
                ]
            );


        const routingBox =
            findResultBox(
                card,
                [
                    "Routing: решение",
                    "Routing decision"
                ]
            );


        const decisionText =
            lower(
                decisionBox
                    ? decisionBox.textContent
                    : ""
            );


        const routingText =
            lower(
                routingBox
                    ? routingBox.textContent
                    : ""
            );


        let bucket =
            "pending";


        let rawDecision =
            null;


        if (
            decisionText.includes(
                "action_required"
            )
            ||
            decisionText.includes(
                "требуется защитное реагирование"
            )
        ) {

            bucket =
                "action_required";

            rawDecision =
                "action_required";

        }

        else if (
            decisionText.includes(
                "soc_review"
            )
            ||
            decisionText.includes(
                "требуется проверка soc"
            )
        ) {

            bucket =
                "soc_review";

            rawDecision =
                "soc_review";

        }

        else if (
            decisionText.includes(
                "allowed"
            )
            ||
            decisionText.includes(
                "эскалация не требуется"
            )
        ) {

            bucket =
                "no_escalation";

            rawDecision =
                "allowed";

        }

        else if (
            routingText.includes(
                "filtered"
            )
            ||
            routingText.includes(
                "отфильтр"
            )
        ) {

            bucket =
                "no_escalation";

            rawDecision =
                "filtered";

        }


        card.dataset
            .decisionBucket =
            bucket;


        card.classList.remove(
            "security-event-card--no-escalation",
            "security-event-card--soc-review",
            "security-event-card--action-required",
            "security-event-card--pending"
        );


        card.classList.add(
            (
                bucket
                === "no_escalation"
            )
                ? "security-event-card--no-escalation"

                : (
                    bucket
                    === "soc_review"
                )
                    ? "security-event-card--soc-review"

                    : (
                        bucket
                        === "action_required"
                    )
                        ? "security-event-card--action-required"

                        : "security-event-card--pending"
        );


        /*
         * Переводим raw Decision в понятную
         * формулировку, но сохраняем различие
         * FILTERED / ALLOWED в detail.
         */

        if (
            decisionBox
            &&
            bucket
            !== "pending"
        ) {

            decisionBox.classList.add(
                "security-result-box--decision"
            );


            const value =
                decisionBox.querySelector(
                    ".security-result-text"
                )
                ||
                decisionBox.querySelector(
                    "strong"
                );


            const detail =
                decisionBox.querySelector(
                    ".security-result-box__detail"
                );


            if (
                bucket
                === "action_required"
            ) {

                decisionBox.classList.add(
                    "security-result-box--action"
                );


                if (value) {

                    value.textContent =
                        "Требуется защитное реагирование";

                }


                if (detail) {

                    detail.textContent =
                        (
                            "Decision Policy: ACTION_REQUIRED. "
                            + "Сигналов достаточно для "
                            + "защитной реакции."
                        );

                }

            }


            if (
                bucket
                === "soc_review"
            ) {

                decisionBox.classList.add(
                    "security-result-box--review"
                );


                if (value) {

                    value.textContent =
                        "Требуется проверка SOC";

                }


                if (detail) {

                    detail.textContent =
                        (
                            "Decision Policy: SOC_REVIEW. "
                            + "Событие требует решения аналитика."
                        );

                }

            }


            if (
                bucket
                === "no_escalation"
            ) {

                decisionBox.classList.add(
                    "security-result-box--allowed"
                );


                if (value) {

                    value.textContent =
                        "Эскалация не требуется";

                }


                if (detail) {

                    if (
                        rawDecision
                        === "filtered"
                    ) {

                        detail.textContent =
                            (
                                "FILTERED: Routing остановил "
                                + "событие до тяжёлого анализа."
                            );

                    }

                    else {

                        detail.textContent =
                            (
                                "ALLOWED: автоматический анализ "
                                + "завершён без эскалации."
                            );

                    }

                }

            }

        }


        return bucket;

    }


    const counts = {

        no_escalation:
            0,

        soc_review:
            0,

        action_required:
            0,

        pending:
            0

    };


    cards.forEach(
        function (card) {

            const bucket =
                classifyEvent(
                    card
                );


            counts[
                bucket
            ] += 1;

        }
    );


    /* =====================================================
       DECISION INBOX
       ===================================================== */

    const statGrid =
        document.querySelector(
            ".security-stat-grid"
        );


    const eventList =
        document.querySelector(
            ".security-event-list"
        );


    if (
        statGrid
        &&
        eventList
        &&
        cards.length
    ) {

        const inbox =
            document.createElement(
                "section"
            );


        inbox.className =
            "security-decision-inbox";


        inbox.innerHTML = `

            <div class="security-decision-inbox__header">

                <div>

                    <span class="security-decision-inbox__eyebrow">
                        ИТОГОВЫЕ РЕШЕНИЯ
                    </span>

                    <h2>
                        Очередь решений
                    </h2>

                    <p>
                        Сводка по текущей выборке событий.
                        Нажмите на карточку, чтобы оставить
                        в журнале только нужную категорию.
                    </p>

                </div>


                <button
                    type="button"
                    class="security-decision-reset"
                    data-decision-filter="all"
                >
                    Показать все события
                </button>

            </div>


            <div class="security-decision-grid">

                <button
                    type="button"
                    class="
                        security-decision-card
                        security-decision-card--safe
                    "
                    data-decision-filter="no_escalation"
                >

                    <span class="security-decision-card__icon">
                        ✓
                    </span>

                    <span class="security-decision-card__body">

                        <span class="security-decision-card__label">
                            Эскалация не требуется
                        </span>

                        <strong>
                            ${counts.no_escalation}
                        </strong>

                        <small>
                            FILTERED + ALLOWED
                        </small>

                    </span>

                </button>


                <button
                    type="button"
                    class="
                        security-decision-card
                        security-decision-card--review
                    "
                    data-decision-filter="soc_review"
                >

                    <span class="security-decision-card__icon">
                        !
                    </span>

                    <span class="security-decision-card__body">

                        <span class="security-decision-card__label">
                            Требуется проверка SOC
                        </span>

                        <strong>
                            ${counts.soc_review}
                        </strong>

                        <small>
                            SOC_REVIEW
                        </small>

                    </span>

                </button>


                <button
                    type="button"
                    class="
                        security-decision-card
                        security-decision-card--action
                    "
                    data-decision-filter="action_required"
                >

                    <span class="security-decision-card__icon">
                        →
                    </span>

                    <span class="security-decision-card__body">

                        <span class="security-decision-card__label">
                            Требуется защитное реагирование
                        </span>

                        <strong>
                            ${counts.action_required}
                        </strong>

                        <small>
                            ACTION_REQUIRED
                        </small>

                    </span>

                </button>

            </div>


            <div class="security-decision-inbox__footer">

                <span data-decision-filter-status>
                    Показаны все события
                </span>

                ${
                    counts.pending > 0
                        ? (
                            "<span>"
                            + counts.pending
                            + " событий ещё ожидают итогового решения"
                            + "</span>"
                        )
                        : ""
                }

            </div>

        `;


        statGrid.insertAdjacentElement(
            "afterend",
            inbox
        );


        const buttons =
            Array.from(
                inbox.querySelectorAll(
                    "[data-decision-filter]"
                )
            );


        const status =
            inbox.querySelector(
                "[data-decision-filter-status]"
            );


        function applyFilter(
            filter
        ) {

            buttons.forEach(
                function (button) {

                    button.classList.toggle(
                        "is-active",
                        (
                            button.dataset
                                .decisionFilter
                            === filter
                        )
                    );

                }
            );


            cards.forEach(
                function (card) {

                    const visible =
                        (
                            filter
                            === "all"
                        )
                        ||
                        (
                            card.dataset
                                .decisionBucket
                            === filter
                        );


                    card.classList.toggle(
                        "security-event-card--filtered-out",
                        !visible
                    );

                }
            );


            if (!status) {
                return;
            }


            if (
                filter
                === "no_escalation"
            ) {

                status.textContent =
                    "Показаны события без эскалации";

            }

            else if (
                filter
                === "soc_review"
            ) {

                status.textContent =
                    "Показаны события для проверки SOC";

            }

            else if (
                filter
                === "action_required"
            ) {

                status.textContent =
                    "Показаны события, требующие реагирования";

            }

            else {

                status.textContent =
                    "Показаны все события";

            }

        }


        buttons.forEach(
            function (button) {

                button.addEventListener(
                    "click",
                    function () {

                        applyFilter(
                            button.dataset
                                .decisionFilter
                        );

                    }
                );

            }
        );

    }


    /* =====================================================
       TECHNICAL DETAILS
       ===================================================== */

    cards.forEach(
        function (card) {

            const technical =
                card.querySelector(
                    ".security-technical"
                );


            if (!technical) {
                return;
            }


            if (
                card.querySelector(
                    ".security-tech-toggle"
                )
            ) {
                return;
            }


            const button =
                document.createElement(
                    "button"
                );


            button.type =
                "button";


            button.className =
                "security-tech-toggle";


            button.textContent =
                "Показать технические данные";


            technical.insertAdjacentElement(
                "beforebegin",
                button
            );


            button.addEventListener(
                "click",
                function () {

                    const open =
                        card.classList.toggle(
                            "security-event-card--technical-open"
                        );


                    button.textContent =
                        open
                            ? "Скрыть технические данные"
                            : "Показать технические данные";

                }
            );

        }
    );


    /* =====================================================
       LOCAL TIME
       ===================================================== */

    document
        .querySelectorAll(
            ".security-technical > div"
        )
        .forEach(
            function (row) {

                const name =
                    row.querySelector(
                        "span"
                    );


                const value =
                    row.querySelector(
                        "strong"
                    );


                if (
                    !name
                    ||
                    !value
                    ||
                    !lower(
                        name.textContent
                    )
                    .includes(
                        "время события"
                    )
                ) {
                    return;
                }


                const raw =
                    clean(
                        value.textContent
                    );


                let normalized =
                    raw;


                /*
                 * SQLite часто хранит UTC
                 * без Z.
                 */
                if (
                    /^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}/
                    .test(
                        normalized
                    )
                    &&
                    !/[zZ]|[+-]\d{2}:\d{2}$/
                    .test(
                        normalized
                    )
                ) {

                    normalized =
                        normalized
                        .replace(
                            " ",
                            "T"
                        )
                        + "Z";

                }


                const date =
                    new Date(
                        normalized
                    );


                if (
                    Number.isNaN(
                        date.getTime()
                    )
                ) {
                    return;
                }


                value.title =
                    "Исходное UTC-время: "
                    + raw;


                value.textContent =
                    new Intl.DateTimeFormat(
                        "ru-RU",
                        {
                            day:
                                "2-digit",

                            month:
                                "2-digit",

                            year:
                                "numeric",

                            hour:
                                "2-digit",

                            minute:
                                "2-digit",

                            second:
                                "2-digit"
                        }
                    )
                    .format(
                        date
                    );

            }
        );

})();