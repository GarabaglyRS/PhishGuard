(function () {

    if (
        window.location.pathname
        !== "/file-analysis"
    ) {
        return;
    }


    const params =
        new URLSearchParams(
            window.location.search
        );


    const jobId =
        params.get(
            "job_id"
        );


    /*
     * Если пользователь просто открыл
     * вкладку "Файл", ничего дополнительно
     * не показываем.
     *
     * Карточка нужна именно после запуска
     * конкретной проверки.
     */
    if (!jobId) {
        return;
    }


    /*
     * Удаляем legacy bridge,
     * если он каким-либо образом остался
     * в DOM после предыдущей версии JS.
     */
    document
        .querySelectorAll(
            ".pg-file-job-bridge"
        )
        .forEach(
            function (element) {

                element.remove();

            }
        );


    /*
     * Используем ТОЛЬКО существующую
     * серверную карточку.
     *
     * Никакой второй карточки не создаём.
     */
    const statusCard =
        document.querySelector(
            ".latest-analysis-card"
        );


    const uploadForm =
        document.querySelector(
            'form[action="/analyze-file"]'
        );


    const uploadCard =
        uploadForm
            ? uploadForm.closest(
                ".analysis-card"
            )
            : null;


    if (
        !statusCard
        ||
        !uploadCard
    ) {
        return;
    }


    /*
     * Старый шаблон держит statusCard
     * внутри page-header.
     *
     * Переносим существующий DOM-узел
     * ПОД форму загрузки.
     *
     * Ничего не копируем.
     */
    uploadCard.insertAdjacentElement(
        "afterend",
        statusCard
    );


    statusCard.classList.add(
        "pg-file-status-card"
    );


    statusCard.setAttribute(
        "aria-live",
        "polite"
    );


    /*
     * Более понятное название.
     */
    const resultLabel =
        statusCard.querySelector(
            ".result-label"
        );


    if (resultLabel) {

        resultLabel.textContent =
            "ПРОВЕРКА ДОКУМЕНТА";

    }


    /*
     * Определяем текущее состояние
     * исключительно для оформления.
     *
     * Backend status не изменяем.
     */
    const title =
        statusCard.querySelector(
            ".section-heading h2"
        );


    const titleText =
        (
            title
                ? title.textContent
                : ""
        )
        .replace(
            /\s+/g,
            " "
        )
        .trim()
        .toLowerCase();


    if (
        statusCard.querySelector(
            ".history-risk"
        )
    ) {

        statusCard.classList.add(
            "pg-file-status-card--completed"
        );

    }

    else if (
        titleText.includes(
            "ошиб"
        )
    ) {

        statusCard.classList.add(
            "pg-file-status-card--failed"
        );

    }

    else {

        statusCard.classList.add(
            "pg-file-status-card--running"
        );

    }


    /*
     * Объясняем связь с My Checks.
     */
    const note =
        statusCard.querySelector(
            ".file-analysis-note"
        );


    if (note) {

        if (
            statusCard.classList.contains(
                "pg-file-status-card--completed"
            )
        ) {

            note.textContent =
                (
                    "Проверка завершена и сохранена "
                    + "в разделе «Мои проверки». "
                    + "Полный отчёт можно открыть ниже."
                );

        }

        else if (
            statusCard.classList.contains(
                "pg-file-status-card--failed"
            )
        ) {

            /*
             * Текст ошибки из backend
             * оставляем как есть.
             */

        }

        else {

            note.textContent =
                (
                    "Проверка выполняется. "
                    + "Она уже сохранена в разделе "
                    + "«Мои проверки», поэтому можно "
                    + "перейти в другой раздел и "
                    + "вернуться к результату позже."
                );

        }

    }


    /*
     * Главная кнопка отчёта.
     */
    const reportLink =
        statusCard.querySelector(
            'a[href^="/my-checks/"]'
        );


    if (reportLink) {

        reportLink.textContent =
            "Открыть полный отчёт →";

        reportLink.classList.add(
            "pg-file-report-link"
        );

    }


    const historyLink =
        statusCard.querySelector(
            'a[href="/my-checks"]'
        );


    if (historyLink) {

        historyLink.textContent =
            "Все мои проверки";

    }


    /*
     * ВАЖНО:
     *
     * здесь НЕТ:
     * - fetch();
     * - setTimeout();
     * - polling;
     * - window.location.reload();
     *
     * Существующий механизм страницы
     * продолжает отвечать за job progress.
     */


    /*
     * После POST пользователь должен увидеть
     * именно состояние анализа,
     * расположенное ПОД формой.
     */
    window.setTimeout(
        function () {

            statusCard.scrollIntoView(
                {
                    behavior:
                        "smooth",

                    block:
                        "start"
                }
            );

        },
        80
    );

})();