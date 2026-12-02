(function () {

    const marker =
        document.querySelector(
            ".admin-ui-marker"
        );


    if (!marker) {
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


    /* =====================================================
       FRIENDLY HISTORY PAGE TITLE
       ===================================================== */

    const path =
        window.location.pathname;


    const pageDescription =
        {

            "/history":
                (
                    "Глобальный журнал URL-проверок. "
                    + "Можно отфильтровать записи "
                    + "по домену и уровню риска."
                ),

            "/history/text":
                (
                    "Глобальный журнал текстовых проверок. "
                    + "Показывает эвристики, NLP "
                    + "и риск найденных URL."
                ),

            "/history/email":
                (
                    "Глобальный журнал EML-писем. "
                    + "Доступны итоговый риск, текст, "
                    + "URL и информация о вложениях."
                ),

            "/history/files":
                (
                    "Глобальный журнал документов. "
                    + "Показывает Fast-риск структуры, "
                    + "текста и URL для PDF, DOCX и XLSX."
                )

        };


    const description =
        document.querySelector(
            ".page-header .page-description"
        );


    if (
        description
        &&
        pageDescription[
            path
        ]
    ) {

        description.textContent =
            pageDescription[
                path
            ];

    }


    /* =====================================================
       TABLE ROW RISK ACCENT
       ===================================================== */

    document
        .querySelectorAll(
            ".history-table tbody tr"
        )
        .forEach(
            function (row) {

                if (
                    row.querySelector(
                        ".history-risk-low"
                    )
                ) {

                    row.classList.add(
                        "admin-history-row--low"
                    );

                }


                if (
                    row.querySelector(
                        ".history-risk-medium"
                    )
                ) {

                    row.classList.add(
                        "admin-history-row--medium"
                    );

                }


                if (
                    row.querySelector(
                        ".history-risk-high"
                    )
                ) {

                    row.classList.add(
                        "admin-history-row--high"
                    );

                }

            }
        );


    /* =====================================================
       REPORT BUTTONS
       ===================================================== */

    document
        .querySelectorAll(
            ".table-link"
        )
        .forEach(
            function (link) {

                if (
                    clean(
                        link.textContent
                    )
                    === "Открыть"
                ) {

                    link.textContent =
                        "Открыть отчёт →";

                }

            }
        );


    /* =====================================================
       LOCAL TIME

       Текущие history templates печатают:
       DD.MM.YYYY HH:MM:SS UTC

       БД остаётся UTC.
       Меняем только представление в браузере.
       ===================================================== */

    const utcPattern =
        /^(\d{2})\.(\d{2})\.(\d{4})\s+(\d{2}):(\d{2}):(\d{2})\s+UTC$/;


    document
        .querySelectorAll(
            ".history-table tbody td:first-child"
        )
        .forEach(
            function (cell) {

                const raw =
                    clean(
                        cell.textContent
                    );


                const match =
                    raw.match(
                        utcPattern
                    );


                if (!match) {
                    return;
                }


                const iso =
                    (
                        match[3]
                        + "-"
                        + match[2]
                        + "-"
                        + match[1]
                        + "T"
                        + match[4]
                        + ":"
                        + match[5]
                        + ":"
                        + match[6]
                        + "Z"
                    );


                const date =
                    new Date(
                        iso
                    );


                if (
                    Number.isNaN(
                        date.getTime()
                    )
                ) {
                    return;
                }


                const formatter =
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
                    );


                cell.innerHTML =
                    "";


                const time =
                    document.createElement(
                        "span"
                    );


                time.className =
                    "admin-local-time";


                time.textContent =
                    formatter.format(
                        date
                    );


                time.title =
                    (
                        "Исходное время: "
                        + raw
                    );


                const timezone =
                    document.createElement(
                        "span"
                    );


                timezone.className =
                    "admin-time-zone";


                timezone.textContent =
                    "локальное время";


                cell.appendChild(
                    time
                );


                cell.appendChild(
                    timezone
                );

            }
        );


    /* =====================================================
       TECHNICAL TERMS

       Не убираем терминологию —
       сотруднику ИБ она нужна.

       Просто объясняем её.
       ===================================================== */

    const glossary =
        {

            "TI":
                (
                    "Threat Intelligence — проверка "
                    + "домена или URL по внешним "
                    + "источникам известных угроз."
                ),

            "NLP":
                (
                    "Семантический анализ текста "
                    + "с помощью языковой модели."
                ),

            "ML":
                (
                    "Оценка URL машинной моделью."
                ),

            "Структура":
                (
                    "Технические признаки документа: "
                    + "активные действия, встроенные "
                    + "объекты и другие свойства файла."
                ),

            "Полнота анализа":
                (
                    "Показывает, применялись ли "
                    + "безопасные лимиты при разборе "
                    + "большого или сложного документа."
                ),

            "Макс. URL-риск":
                (
                    "Наибольший риск среди URL, "
                    + "обнаруженных внутри сообщения."
                ),

            "Отправитель":
                (
                    "В privacy-safe истории сохраняется "
                    + "домен отправителя, а не полный "
                    + "email-адрес."
                )

        };


    document
        .querySelectorAll(
            ".history-table th"
        )
        .forEach(
            function (heading) {

                const term =
                    clean(
                        heading.textContent
                    );


                const explanation =
                    glossary[
                        term
                    ];


                if (!explanation) {
                    return;
                }


                const help =
                    document.createElement(
                        "span"
                    );


                help.className =
                    "admin-term-help";


                help.textContent =
                    "?";


                help.title =
                    explanation;


                help.setAttribute(
                    "aria-label",
                    explanation
                );


                help.tabIndex =
                    0;


                heading.appendChild(
                    help
                );

            }
        );


    /*
     * Фильтр файлов использует тот же
     * технический термин.
     */

    document
        .querySelectorAll(
            ".history-filters label"
        )
        .forEach(
            function (label) {

                const term =
                    clean(
                        label.textContent
                    );


                const explanation =
                    glossary[
                        term
                    ];


                if (!explanation) {
                    return;
                }


                const help =
                    document.createElement(
                        "span"
                    );


                help.className =
                    "admin-term-help";


                help.textContent =
                    "?";


                help.title =
                    explanation;


                help.tabIndex =
                    0;


                label.appendChild(
                    help
                );

            }
        );

})();