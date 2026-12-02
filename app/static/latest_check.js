/* =========================================================
   PHISHGUARD UI

   1. Карточка последней пользовательской проверки.
   2. Компактное представление длинных аналитических отчётов.

   Аналитическая логика и backend не изменяются.
   ========================================================= */


/* =========================================================
   LATEST CHECK
   Существующее поведение сохраняется.
   ========================================================= */

(function () {

    const slots =
        document.querySelectorAll(
            "[data-latest-check-type]"
        );


    if (!slots.length) {
        return;
    }


    const labels = {
        url: "URL",
        text: "Текст",
        email: "Письмо",
        file: "Файл"
    };


    function statusText(data) {

        if (data.status === "queued") {
            return "Ожидает выполнения";
        }

        if (data.status === "running") {

            return (
                `Выполняется — ${data.progress}%`
            );
        }

        if (data.status === "completed") {
            return "Завершено";
        }

        if (data.status === "failed") {
            return "Ошибка";
        }

        return data.status;
    }


    function buildCard(
        slot,
        data
    ) {

        slot.innerHTML = "";


        const card =
            document.createElement(
                "section"
            );

        card.className =
            "latest-user-check";


        const content =
            document.createElement(
                "div"
            );

        content.className =
            "latest-user-check__content";


        const label =
            document.createElement(
                "span"
            );

        label.className =
            "latest-user-check__label";

        label.textContent =
            `Последняя проверка: ${
                labels[
                    data.analysis_type
                ]
                || data.analysis_type
            }`;


        const title =
            document.createElement(
                "strong"
            );

        title.className =
            "latest-user-check__title";

        title.textContent =
            statusText(
                data
            );


        const stage =
            document.createElement(
                "span"
            );

        stage.className =
            "latest-user-check__stage";


        if (
            data.status === "running"
            ||
            data.status === "queued"
        ) {

            stage.textContent =
                data.current_stage
                || "Выполняется анализ";

        }

        else if (
            data.status === "completed"
            &&
            data.result_score !== null
        ) {

            stage.textContent =
                `Итоговый риск: ${
                    data.result_score
                }/100`;

        }

        else {

            stage.textContent =
                "Откройте проверку "
                + "для просмотра результата.";

        }


        content.appendChild(
            label
        );

        content.appendChild(
            title
        );

        content.appendChild(
            stage
        );


        const link =
            document.createElement(
                "a"
            );

        link.className =
            "latest-user-check__link";

        link.href =
            data.detail_url;

        link.textContent =
            "Открыть";


        card.appendChild(
            content
        );

        card.appendChild(
            link
        );


        slot.appendChild(
            card
        );
    }


    async function loadSlot(
        slot
    ) {

        const analysisType =
            slot.dataset
                .latestCheckType;


        try {

            const response =
                await fetch(
                    `/api/v1/my-checks/latest/${analysisType}`,
                    {
                        credentials:
                            "same-origin"
                    }
                );


            if (!response.ok) {
                return;
            }


            const data =
                await response.json();


            if (!data.exists) {
                return;
            }


            buildCard(
                slot,
                data
            );


            if (
                data.status === "queued"
                ||
                data.status === "running"
            ) {

                window.setTimeout(
                    function () {

                        loadSlot(
                            slot
                        );

                    },
                    1500
                );

            }

        }

        catch (error) {

            window.setTimeout(
                function () {

                    loadSlot(
                        slot
                    );

                },
                3000
            );

        }
    }


    slots.forEach(
        function (slot) {

            loadSlot(
                slot
            );

        }
    );

})();



/* =========================================================
   COMPACT ANALYSIS RESULTS
   Только UI.

   Длинные rich reports сохраняются полностью,
   но вторичные блоки становятся раскрывающимися.
   ========================================================= */

(function () {

    const sectionSelector =
        ".saved-component-section, "
        + ".trust-section";


    /* -----------------------------------------------------
       Ищем корневые report-карточки.

       На обычных страницах:
       .result-card

       На /my-checks/{job_id}:
       иногда report расположен непосредственно
       внутри .analysis-card.
       ----------------------------------------------------- */

    const resultRoots =
        Array.from(
            document.querySelectorAll(
                ".result-card"
            )
        );


    const detailRoots =
        Array.from(
            document.querySelectorAll(
                ".analysis-card"
            )
        )
        .filter(
            function (card) {

                return (
                    !card.querySelector(
                        ".result-card"
                    )
                    &&
                    card.querySelector(
                        sectionSelector
                    )
                );

            }
        );


    const roots = [
        ...resultRoots,
        ...detailRoots
    ];


    if (!roots.length) {
        return;
    }


    /* =====================================================
       СТИЛИ
       ===================================================== */

    function installStyles() {

        if (
            document.getElementById(
                "pg-compact-results-style"
            )
        ) {
            return;
        }


        const style =
            document.createElement(
                "style"
            );


        style.id =
            "pg-compact-results-style";


        style.textContent = `

            /* =============================================
               VIEW CONTROLS
               ============================================= */

            .pg-result-view-controls {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 24px;

                margin:
                    28px 0
                    18px;

                padding:
                    18px 20px;

                border:
                    1px solid
                    #dbe5f5;

                border-radius:
                    16px;

                background:
                    linear-gradient(
                        135deg,
                        #ffffff,
                        #f5f8ff
                    );
            }


            .pg-result-view-controls__text {
                min-width: 0;
            }


            .pg-result-view-controls__eyebrow {
                display: block;

                margin-bottom:
                    4px;

                color:
                    #155eef;

                font-size:
                    13px;

                font-weight:
                    800;

                letter-spacing:
                    0.075em;

                text-transform:
                    uppercase;
            }


            .pg-result-view-controls__description {
                display: block;

                max-width:
                    850px;

                color:
                    #475467;

                font-size:
                    16px;

                line-height:
                    1.5;
            }


            .pg-result-view-controls__button {
                appearance: none;

                min-height:
                    48px !important;

                padding:
                    0 18px !important;

                flex:
                    0 0 auto;

                border:
                    1px solid
                    #c7d7fe !important;

                border-radius:
                    12px !important;

                color:
                    #1849a9 !important;

                background:
                    #ffffff !important;

                box-shadow:
                    none !important;

                font-size:
                    15px !important;

                font-weight:
                    750 !important;

                cursor: pointer;
            }


            .pg-result-view-controls__button:hover {
                color:
                    #004eeb !important;

                border-color:
                    #84adff !important;

                background:
                    #f5f8ff !important;

                transform:
                    none !important;

                box-shadow:
                    none !important;
            }


            /* =============================================
               COLLAPSIBLE CARDS
               ============================================= */

            .pg-collapsible-section {
                position: relative;

                overflow: hidden;

                transition:
                    border-color
                    0.16s ease,
                    box-shadow
                    0.16s ease;
            }


            .pg-collapsible-section:hover {
                border-color:
                    #d0d5dd !important;
            }


            .pg-section-toggle {
                appearance: none;

                display: flex !important;

                width: 100%;

                min-height:
                    50px !important;

                margin:
                    13px 0 0 !important;

                padding:
                    0 15px !important;

                align-items: center;

                justify-content:
                    space-between;

                gap:
                    20px;

                border:
                    1px solid
                    #e4e7ec !important;

                border-radius:
                    12px !important;

                color:
                    #344054 !important;

                background:
                    #f8fafc !important;

                box-shadow:
                    none !important;

                font-size:
                    15px !important;

                font-weight:
                    700 !important;

                text-align:
                    left;

                cursor: pointer;
            }


            .pg-section-toggle:hover {
                color:
                    #155eef !important;

                border-color:
                    #c7d7fe !important;

                background:
                    #f5f8ff !important;

                transform:
                    none !important;

                box-shadow:
                    none !important;
            }


            .pg-section-toggle__hint {
                color:
                    #667085;

                font-size:
                    14px;

                font-weight:
                    600;
            }


            .pg-section-toggle__action {
                display:
                    inline-flex;

                align-items:
                    center;

                gap:
                    9px;

                flex:
                    0 0 auto;

                color:
                    #155eef;

                white-space:
                    nowrap;
            }


            .pg-section-toggle__chevron {
                display:
                    inline-block;

                font-size:
                    20px;

                line-height:
                    1;

                transition:
                    transform
                    0.16s ease;
            }


            .pg-collapsible-section:not(.pg-collapsed)
            .pg-section-toggle__chevron {
                transform:
                    rotate(180deg);
            }


            /* =============================================
               COLLAPSED STATE
               ============================================= */

            .pg-collapsed
            > .pg-collapsible-body {
                display:
                    none !important;
            }


            .pg-collapsible-section:not(.pg-collapsed)
            > .pg-collapsible-body {
                animation:
                    pg-result-reveal
                    0.16s ease;
            }


            @keyframes pg-result-reveal {

                from {
                    opacity: 0;

                    transform:
                        translateY(-4px);
                }

                to {
                    opacity: 1;

                    transform:
                        translateY(0);
                }

            }


            /* =============================================
               МЕНЬШЕ ВЕРТИКАЛЬНОГО СКРОЛЛА
               ============================================= */

            .pg-compact-root
            .saved-component-section,

            .pg-compact-root
            .trust-section {
                margin-top:
                    14px !important;
            }


            /* =============================================
               DETAILS — 2 КОЛОНКИ НА ШИРОКОМ ЭКРАНЕ
               ============================================= */

            .pg-compact-root
            .url-details,

            .pg-compact-root
            .embedded-url-details {
                grid-template-columns:
                    repeat(
                        2,
                        minmax(
                            0,
                            1fr
                        )
                    )
                    !important;

                gap:
                    0 !important;
            }


            .pg-compact-root
            .url-details > div,

            .pg-compact-root
            .embedded-url-details > div {
                min-width: 0;

                border-right:
                    1px solid
                    #eef1f5;
            }


            /* =============================================
               EVIDENCE — 2 КОЛОНКИ
               ============================================= */

            .pg-compact-root
            .evidence-list {
                grid-template-columns:
                    repeat(
                        2,
                        minmax(
                            0,
                            1fr
                        )
                    )
                    !important;

                align-items:
                    stretch;
            }


            .pg-compact-root
            .evidence-item {
                height:
                    100%;

                box-sizing:
                    border-box;
            }


            /* =============================================
               RESPONSIVE
               ============================================= */

            @media (
                max-width: 900px
            ) {

                .pg-result-view-controls {
                    align-items:
                        stretch;

                    flex-direction:
                        column;
                }


                .pg-result-view-controls__button {
                    width:
                        100%;
                }


                .pg-compact-root
                .url-details,

                .pg-compact-root
                .embedded-url-details,

                .pg-compact-root
                .evidence-list {
                    grid-template-columns:
                        1fr !important;
                }


                .pg-compact-root
                .url-details > div,

                .pg-compact-root
                .embedded-url-details > div {
                    border-right:
                        0;
                }

            }


            /* =============================================
               PRINT

               Для печати скрытые разделы показываются
               полностью.
               ============================================= */

            @media print {

                .pg-result-view-controls,
                .pg-section-toggle {
                    display:
                        none !important;
                }


                .pg-collapsed
                > .pg-collapsible-body {
                    display:
                        block !important;
                }

            }

        `;


        document.head.appendChild(
            style
        );
    }


    /* =====================================================
       SECTION HELPERS
       ===================================================== */

    function directHeading(
        section
    ) {

        for (
            const child
            of section.children
        ) {

            if (
                child.matches(
                    "h2, h3, h4, "
                    + ".section-heading"
                )
            ) {

                return child;

            }

        }

        return null;
    }


    function sectionTitle(
        section
    ) {

        const heading =
            directHeading(
                section
            );


        if (!heading) {
            return "";
        }


        return (
            heading.textContent
            || ""
        )
        .replace(
            /\s+/g,
            " "
        )
        .trim();
    }


    /* =====================================================
       DEEP НЕ СВОРАЧИВАЕМ ПО УМОЛЧАНИЮ

       Так кнопка Deep остаётся сразу видна.
       ===================================================== */

    function shouldStartOpen(
        section
    ) {

        const text =
            sectionTitle(
                section
            )
            .toLowerCase();


        return (
            text.includes(
                "deep"
            )
            ||
            text.includes(
                "глубок"
            )
        );
    }


    function updateSectionButton(
        section,
        button
    ) {

        const collapsed =
            section.classList.contains(
                "pg-collapsed"
            );


        const hint =
            button.querySelector(
                ".pg-section-toggle__hint"
            );


        const action =
            button.querySelector(
                ".pg-section-toggle__action-text"
            );


        button.setAttribute(
            "aria-expanded",
            collapsed
                ? "false"
                : "true"
        );


        if (hint) {

            hint.textContent =
                collapsed
                    ? "Подробности скрыты для компактного просмотра"
                    : "Подробности показаны";

        }


        if (action) {

            action.textContent =
                collapsed
                    ? "Показать"
                    : "Свернуть";

        }
    }


    /* =====================================================
       ПРЕВРАЩАЕМ ОБЫЧНУЮ SECTION В ACCORDION-CARD
       ===================================================== */

    function prepareSection(
        section
    ) {

        if (
            section.dataset
                .pgCompactReady
            === "1"
        ) {
            return;
        }


        const heading =
            directHeading(
                section
            );


        if (!heading) {
            return;
        }


        section.dataset
            .pgCompactReady = "1";


        section.classList.add(
            "pg-collapsible-section"
        );


        const button =
            document.createElement(
                "button"
            );


        button.type =
            "button";


        button.className =
            "pg-section-toggle";


        button.innerHTML = `
            <span
                class="pg-section-toggle__hint"
            ></span>

            <span
                class="pg-section-toggle__action"
            >

                <span
                    class="pg-section-toggle__action-text"
                ></span>

                <span
                    class="pg-section-toggle__chevron"
                    aria-hidden="true"
                >
                    ⌄
                </span>

            </span>
        `;


        heading.insertAdjacentElement(
            "afterend",
            button
        );


        Array.from(
            section.children
        )
        .forEach(
            function (child) {

                if (
                    child === heading
                    ||
                    child === button
                ) {
                    return;
                }


                child.classList.add(
                    "pg-collapsible-body"
                );

            }
        );


        if (
            !shouldStartOpen(
                section
            )
        ) {

            section.classList.add(
                "pg-collapsed"
            );

        }


        updateSectionButton(
            section,
            button
        );


        button.addEventListener(
            "click",
            function () {

                section.classList.toggle(
                    "pg-collapsed"
                );


                updateSectionButton(
                    section,
                    button
                );


                updateRootControl(
                    section.closest(
                        ".pg-compact-root"
                    )
                );

            }
        );
    }


    function collapsibleSections(
        root
    ) {

        return Array.from(
            root.querySelectorAll(
                sectionSelector
            )
        )
        .filter(
            function (section) {

                return (
                    section.dataset
                        .pgCompactReady
                    === "1"
                );

            }
        );
    }


    /* =====================================================
       ОБЩАЯ КНОПКА:
       "Развернуть все / Свернуть детали"
       ===================================================== */

    function updateRootControl(
        root
    ) {

        if (!root) {
            return;
        }


        const control =
            root.querySelector(
                ":scope > "
                + ".pg-result-view-controls"
            );


        if (!control) {
            return;
        }


        const sections =
            collapsibleSections(
                root
            );


        const allOpen =
            sections.length > 0
            &&
            sections.every(
                function (section) {

                    return (
                        !section
                            .classList
                            .contains(
                                "pg-collapsed"
                            )
                    );

                }
            );


        const button =
            control.querySelector(
                ".pg-result-view-controls__button"
            );


        const description =
            control.querySelector(
                ".pg-result-view-controls__description"
            );


        if (button) {

            button.textContent =
                allOpen
                    ? "Свернуть детали"
                    : "Развернуть все детали";

        }


        if (description) {

            description.textContent =
                allOpen

                    ? (
                        "Сейчас показан полный "
                        + "технический отчёт."
                    )

                    : (
                        "Итог и основные оценки "
                        + "остаются на экране, "
                        + "а подробные блоки можно "
                        + "раскрывать по одному."
                    );

        }
    }


    function addRootControl(
        root
    ) {

        const sections =
            collapsibleSections(
                root
            );


        if (!sections.length) {
            return;
        }


        if (
            root.querySelector(
                ":scope > "
                + ".pg-result-view-controls"
            )
        ) {
            return;
        }


        const control =
            document.createElement(
                "div"
            );


        control.className =
            "pg-result-view-controls";


        control.innerHTML = `
            <div
                class="pg-result-view-controls__text"
            >

                <span
                    class="pg-result-view-controls__eyebrow"
                >
                    Представление результата
                </span>

                <span
                    class="pg-result-view-controls__description"
                ></span>

            </div>


            <button
                type="button"
                class="pg-result-view-controls__button"
            ></button>
        `;


        const firstSection =
            sections[0];


        firstSection.insertAdjacentElement(
            "beforebegin",
            control
        );


        const button =
            control.querySelector(
                ".pg-result-view-controls__button"
            );


        button.addEventListener(
            "click",
            function () {

                const currentSections =
                    collapsibleSections(
                        root
                    );


                const allOpen =
                    currentSections.every(
                        function (section) {

                            return (
                                !section
                                    .classList
                                    .contains(
                                        "pg-collapsed"
                                    )
                            );

                        }
                    );


                currentSections.forEach(
                    function (section) {

                        section.classList.toggle(
                            "pg-collapsed",
                            allOpen
                        );


                        const sectionButton =
                            section.querySelector(
                                ":scope > "
                                + ".pg-section-toggle"
                            );


                        if (sectionButton) {

                            updateSectionButton(
                                section,
                                sectionButton
                            );

                        }

                    }
                );


                updateRootControl(
                    root
                );

            }
        );


        updateRootControl(
            root
        );
    }


    /* =====================================================
       INIT
       ===================================================== */

    installStyles();


    roots.forEach(
        function (root) {

            root.classList.add(
                "pg-compact-root"
            );


            root.querySelectorAll(
                sectionSelector
            )
            .forEach(
                prepareSection
            );


            addRootControl(
                root
            );

        }
    );

})();