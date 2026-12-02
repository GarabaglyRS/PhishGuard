(function () {

    const elements =
        document.querySelectorAll(
            "[data-utc-datetime]"
        );


    if (!elements.length) {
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
                    "2-digit"
            }
        );


    elements.forEach(
        function (element) {

            const value =
                element.dataset
                    .utcDatetime;


            const date =
                new Date(
                    value
                );


            if (
                Number.isNaN(
                    date.getTime()
                )
            ) {
                return;
            }


            const utcText =
                element.textContent
                .trim();


            element.textContent =
                formatter.format(
                    date
                );


            element.title =
                (
                    "Показано локальное время браузера. "
                    + "Исходное время: "
                    + utcText
                );

        }
    );

})();