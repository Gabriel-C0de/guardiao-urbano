
document.addEventListener("DOMContentLoaded", () => {
    const elementoMapa = document.getElementById("mapa");

    if (!elementoMapa || typeof L === "undefined") {
        console.error("Mapa ou biblioteca Leaflet não encontrados.");
        return;
    }

    const mapa = L.map("mapa").setView(
        [-23.4543, -46.5337],
        12
    );

    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            attribution: "&copy; OpenStreetMap contributors",
            maxZoom: 19
        }
    ).addTo(mapa);

    const grupoMarcadores = L.featureGroup().addTo(mapa);

    function obterCor(gravidade) {
        const nivel = String(gravidade || "").trim().toLowerCase();

        if (nivel === "alta") return "#dc2626";

        if (nivel === "média" || nivel === "media") {
            return "#f59e0b";
        }

        if (nivel === "baixa") return "#16a34a";

        return "#64748b";
    }

    function obterClasseGravidade(gravidade) {
        const nivel = String(gravidade || "").trim().toLowerCase();

        if (nivel === "alta") return "severity-high";

        if (nivel === "média" || nivel === "media") {
            return "severity-medium";
        }

        if (nivel === "baixa") return "severity-low";

        return "severity-unknown";
    }

    function possuiCoordenadas(item) {
        if (
            item.latitude === null ||
            item.longitude === null ||
            item.latitude === "" ||
            item.longitude === ""
        ) {
            return false;
        }

        const latitude = Number(item.latitude);
        const longitude = Number(item.longitude);

        return (
            Number.isFinite(latitude) &&
            Number.isFinite(longitude) &&
            latitude >= -90 &&
            latitude <= 90 &&
            longitude >= -180 &&
            longitude <= 180
        );
    }

    function criarPopup(item) {
        const conteudo = document.createElement("div");

        const titulo = document.createElement("strong");
        titulo.textContent = item.problema || "Problema não identificado";

        const endereco = document.createElement("p");
        endereco.textContent = item.endereco || "Endereço não informado";

        const categoria = document.createElement("p");
        categoria.textContent =
            "Categoria: " + (item.categoria || "Não informada");

        const gravidade = document.createElement("p");
        gravidade.textContent =
            "Gravidade: " + (item.gravidade || "Indeterminada");

        const status = document.createElement("p");
        status.textContent = "Status: " + (item.status || "Pendente");

        const link = document.createElement("a");
        link.textContent = "Ver ocorrência";
        link.href = "/ocorrencia/" + encodeURIComponent(item.id);

        conteudo.append(
            titulo,
            endereco,
            categoria,
            gravidade,
            status,
            link
        );

        return conteudo;
    }

    function adicionarMarcador(item) {
        const cor = obterCor(item.gravidade);

        const marcador = L.circleMarker(
            [Number(item.latitude), Number(item.longitude)],
            {
                radius: 9,
                color: cor,
                fillColor: cor,
                fillOpacity: 0.85,
                weight: 2
            }
        );

        marcador.bindPopup(criarPopup(item));
        marcador.addTo(grupoMarcadores);
    }

    function adicionarNaLista(item, temLocalizacao) {
        const lista = document.getElementById("lista-ocorrencias");

        if (!lista) return;

        const cartao = document.createElement("article");
        cartao.className = "occurrence-item";

        const titulo = document.createElement("strong");
        titulo.textContent =
            item.problema || "Problema aguardando análise";

        const endereco = document.createElement("p");
        endereco.textContent =
            item.endereco || "Endereço não informado";

        const gravidade = document.createElement("span");
        gravidade.className =
            "severity-label " + obterClasseGravidade(item.gravidade);

        gravidade.textContent =
            item.gravidade || "Indeterminada";

        const localizacao = document.createElement("p");
        localizacao.textContent = temLocalizacao
            ? "Localização disponível no mapa"
            : "Ainda sem coordenadas cadastradas";

        const link = document.createElement("a");
        link.textContent = "Ver detalhes";
        link.href = "/ocorrencia/" + encodeURIComponent(item.id);

        cartao.append(
            titulo,
            endereco,
            gravidade,
            localizacao,
            link
        );

        lista.appendChild(cartao);
    }

    function atualizarEstatisticas(ocorrencias) {
        const total = ocorrencias.length;

        const alta = ocorrencias.filter(item =>
            String(item.gravidade || "").trim().toLowerCase() === "alta"
        ).length;

        const semLocalizacao = ocorrencias.filter(
            item => !possuiCoordenadas(item)
        ).length;

        const elementoTotal = document.getElementById("total-ativas");
        const elementoAlta = document.getElementById("total-alta");
        const elementoSemLocalizacao = document.getElementById(
            "total-sem-localizacao"
        );

        if (elementoTotal) elementoTotal.textContent = total;
        if (elementoAlta) elementoAlta.textContent = alta;

        if (elementoSemLocalizacao) {
            elementoSemLocalizacao.textContent = semLocalizacao;
        }
    }

    async function carregarOcorrencias() {
        const mensagem = document.getElementById("mensagem-mapa");
        const lista = document.getElementById("lista-ocorrencias");

        try {
            const resposta = await fetch("/api/ocorrencias");

            if (!resposta.ok) {
                throw new Error("Erro ao consultar ocorrências.");
            }

            const ocorrencias = await resposta.json();

            if (!Array.isArray(ocorrencias)) {
                throw new Error("Formato de resposta inválido.");
            }

            if (lista) lista.innerHTML = "";

            grupoMarcadores.clearLayers();

            atualizarEstatisticas(ocorrencias);

            if (ocorrencias.length === 0) {
                if (mensagem) {
                    mensagem.textContent =
                        "Nenhuma ocorrência ativa foi encontrada.";
                }
                return;
            }

            let quantidadeComLocalizacao = 0;

            ocorrencias.forEach(item => {
                const temLocalizacao = possuiCoordenadas(item);

                adicionarNaLista(item, temLocalizacao);

                if (temLocalizacao) {
                    adicionarMarcador(item);
                    quantidadeComLocalizacao++;
                }
            });

            if (quantidadeComLocalizacao > 0) {
                mapa.fitBounds(
                    grupoMarcadores.getBounds(),
                    {
                        padding: [35, 35],
                        maxZoom: 15
                    }
                );

                if (mensagem) {
                    mensagem.textContent =
                        `${quantidadeComLocalizacao} ocorrência(s) no mapa.`;
                }
            } else if (mensagem) {
                mensagem.textContent =
                    "As ocorrências existem, mas ainda não possuem coordenadas.";
            }

        } catch (erro) {
            console.error("Erro ao carregar ocorrências:", erro);

            if (mensagem) {
                mensagem.textContent =
                    "Não foi possível carregar as ocorrências. Tente novamente.";
            }
        }
    }

    window.addEventListener("load", () => {
        setTimeout(() => mapa.invalidateSize(), 200);
    });

    carregarOcorrencias();
});
