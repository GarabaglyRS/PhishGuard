(function () {

    const path =
        window.location.pathname;


    if (
        !path.startsWith(
            "/my-checks/"
        )
    ) {
        return;
    }


    function normalize(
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


    function sectionHeading(
        section
    ) {

        const heading =
            section.querySelector(
                ":scope > h3, "
                + ":scope > .section-heading h3"
            );

        return heading;
    }


    /* =====================================================
       1. EMAIL ATTACHMENTS

       Старый Email report содержит metadata +
       старый PDF result.

       Новый child File report содержит
       полноценный Fast + Deep.

       Поддерживаемый документ показываем
       только один раз.
       ===================================================== */

    const sections =
        Array.from(
            document.querySelectorAll(
                ".saved-component-section"
            )
        );


    const canonicalDocuments =
        sections.find(
            function (section) {

                const heading =
                    sectionHeading(
                        section
                    );

                if (!heading) {
                    return false;
                }

                const text =
                    normalize(
                        heading.textContent
                    );

                return (
                    text
                    === "Проверка вложенных документов"
                    ||
                    text
                    === "Глубокий анализ вложенных документов"
                );

            }
        );


    const legacyAttachments =
        sections.find(
            function (section) {

                const heading =
                    sectionHeading(
                        section
                    );

                if (!heading) {
                    return false;
                }

                return (
                    normalize(
                        heading.textContent
                    )
                    === "Вложения"
                );

            }
        );


    if (
        canonicalDocuments
        &&
        legacyAttachments
    ) {

        const items =
            Array.from(
                legacyAttachments
                .querySelectorAll(
                    ":scope "
                    + ".email-attachment-item"
                )
            );


        items.forEach(
            function (item) {

                let extension =
                    "";


                const rows =
                    Array.from(
                        item.querySelectorAll(
                            "dl > div"
                        )
                    );


                rows.forEach(
                    function (row) {

                        const dt =
                            row.querySelector(
                                "dt"
                            );

                        const dd =
                            row.querySelector(
                                "dd"
                            );


                        if (
                            dt
                            &&
                            dd
                            &&
                            normalize(
                                dt.textContent
                            )
                            === "Расширение"
                        ) {

                            extension =
                                normalize(
                                    dd.textContent
                                )
                                .toLowerCase();

                        }

                    }
                );


                if (
                    [
                        "pdf",
                        "docx",
                        "xlsx"
                    ].includes(
                        extension
                    )
                ) {

                    /*
                     * Для поддерживаемого документа
                     * полная проверка уже отображена
                     * в canonicalDocuments.
                     */
                    item.hidden =
                        true;

                }

            }
        );


        const remaining =
            items.filter(
                function (item) {

                    return (
                        !item.hidden
                    );

                }
            );


        if (
            remaining.length
            === 0
        ) {

            legacyAttachments.hidden =
                true;

        }

        else {

            const heading =
                sectionHeading(
                    legacyAttachments
                );


            if (heading) {

                heading.textContent =
                    "Другие вложения";

            }


            const note =
                document.createElement(
                    "p"
                );

            note.className =
                "pg-employee-explainer";

            note.textContent =
                (
                    "PDF, DOCX и XLSX показаны "
                    + "ниже в блоке проверки документов. "
                    + "Здесь оставлены только остальные "
                    + "вложения письма."
                );


            if (heading) {

                heading.insertAdjacentElement(
                    "afterend",
                    note
                );

            }

        }

    }


    /* =====================================================
       2. SEMANTIC NLP CATEGORIES

       Для сотрудника нет смысла сразу видеть
       восемь категорий с 0.02%.

       По умолчанию:
       - только detected;
       - если detected нет — самая вероятная;
       - остальные доступны по кнопке.
       ===================================================== */

    const documentOrEmailDetail =
        Boolean(
            canonicalDocuments
            ||
            document.querySelector(
                "#deep-analysis"
            )
        );


    if (documentOrEmailDetail) {

        const lists =
            Array.from(
                document.querySelectorAll(
                    ".nlp-category-list"
                )
            );


        lists.forEach(
            function (list) {

                if (
                    list.dataset
                        .employeeUiReady
                    === "1"
                ) {
                    return;
                }


                const items =
                    Array.from(
                        list.querySelectorAll(
                            ".nlp-category-item"
                        )
                    );


                if (
                    items.length
                    <= 1
                ) {
                    return;
                }


                list.dataset
                    .employeeUiReady =
                    "1";


                const detected =
                    items.filter(
                        function (item) {

                            return (
                                normalize(
                                    item.textContent
                                )
                                .includes(
                                    "Выраженный смысловой признак"
                                )
                            );

                        }
                    );


                const visibleItems =
                    detected.length
                    ? detected
                    : [
                        items[0]
                    ];


                items.forEach(
                    function (item) {

                        if (
                            !visibleItems.includes(
                                item
                            )
                        ) {

                            item.classList.add(
                                "pg-semantic-secondary"
                            );

                        }

                    }
                );


                const toolbar =
                    document.createElement(
                        "div"
                    );

                toolbar.className =
                    "pg-semantic-toolbar";


                const message =
                    document.createElement(
                        "span"
                    );


                message.textContent =
                    detected.length
                        ? (
                            "Показаны только выраженные "
                            + "смысловые признаки."
                        )
                        : (
                            "Выраженных категорий нет. "
                            + "Показана наиболее вероятная."
                        );


                const button =
                    document.createElement(
                        "button"
                    );

                button.type =
                    "button";

                button.className =
                    "pg-semantic-toggle";

                button.textContent =
                    `Показать все (${items.length})`;


                let expanded =
                    false;


                button.addEventListener(
                    "click",
                    function () {

                        expanded =
                            !expanded;


                        list.classList.toggle(
                            "pg-semantic-expanded",
                            expanded
                        );


                        button.textContent =
                            expanded
                                ? "Скрыть второстепенные"
                                : `Показать все (${items.length})`;

                    }
                );


                toolbar.appendChild(
                    message
                );

                toolbar.appendChild(
                    button
                );


                list.insertAdjacentElement(
                    "beforebegin",
                    toolbar
                );


                const parentSection =
                    list.closest(
                        ".saved-component-section"
                    );


                if (parentSection) {

                    const heading =
                        sectionHeading(
                            parentSection
                        );


                    if (
                        heading
                        &&
                        normalize(
                            heading.textContent
                        )
                        === "Семантические NLP-категории"
                    ) {

                        heading.textContent =
                            "Смысловые признаки текста";

                    }

                }

            }
        );

    }


    /* =====================================================
       3. HUMAN-FRIENDLY TOOLTIP GLOSSARY
       ===================================================== */

    const glossary = {

        "Threat Intelligence":
            (
                "Проверка URL или домена "
                + "по внешним источникам известных угроз."
            ),

        "TI":
            (
                "Threat Intelligence — проверка "
                + "по внешним источникам известных угроз."
            ),

        "Launch":
            (
                "Команда PDF, способная инициировать "
                + "запуск внешнего файла или программы. "
                + "Наличие повышает риск."
            ),

        "JavaScript":
            (
                "Встроенный сценарий PDF. "
                + "Сам по себе не всегда вредоносен, "
                + "но требует дополнительного внимания."
            ),

        "OpenAction":
            (
                "Действие, которое PDF может попытаться "
                + "выполнить автоматически при открытии."
            ),

        "Additional Actions":
            (
                "Дополнительные автоматические действия "
                + "PDF при различных событиях документа."
            ),

        "SPF":
            (
                "Проверяет, разрешён ли серверу "
                + "отправлять почту от имени домена."
            ),

        "DKIM":
            (
                "Криптографическая подпись письма, "
                + "помогающая проверить его подлинность."
            ),

        "DMARC":
            (
                "Политика домена, объединяющая результаты "
                + "SPF и DKIM."
            ),

        "SHA-256":
            (
                "Цифровой отпечаток файла. "
                + "Позволяет однозначно связать результаты "
                + "анализа с конкретным документом."
            ),

        "NLP":
            (
                "Семантический анализ текста "
                + "с помощью языковой модели."
            ),

        "Структура":
            (
                "Технические свойства документа: "
                + "активные действия, встроенные объекты "
                + "и другие структурные признаки."
            ),

        "Анализ ограничен":
            (
                "Анализатор достиг безопасного лимита "
                + "по объёму или содержимому. "
                + "Это не означает автоматически, "
                + "что файл вредоносный."
            ),

        "Проверка выполнена с ограничениями":
            (
                "Анализатор достиг безопасного лимита "
                + "по объёму или содержимому. "
                + "Это не является самостоятельным "
                + "признаком фишинга."
            ),

        "Deep":
            (
                "Углублённый семантический анализ "
                + "выбранных информативных фрагментов. "
                + "Его балл не складывается с Fast."
            ),

        "Fast risk":
            (
                "Итог быстрой проверки документа. "
                + "Учитывает структуру, текст и URL."
            )

    };


    const glossaryTargets =
        document.querySelectorAll(
            "dt, "
            + ".email-auth-grid span, "
            + ".pg-document-scores span"
        );


    glossaryTargets.forEach(
        function (element) {

            const term =
                normalize(
                    element.textContent
                );


            const explanation =
                glossary[
                    term
                ];


            if (
                !explanation
                ||
                element.querySelector(
                    ".pg-help-dot"
                )
            ) {
                return;
            }


            const help =
                document.createElement(
                    "span"
                );

            help.className =
                "pg-help-dot";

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


            element.appendChild(
                help
            );

        }
    );

})();