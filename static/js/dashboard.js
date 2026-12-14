
async function carregarDashboard() {
    const elemento = document.getElementById("categoryChart");

    if (!elemento || typeof Chart === "undefined") {
        return;
    }

    try {
        const resposta = await fetch("/api/estatisticas");

        if (!resposta.ok) {
            throw new Error("Não foi possível carregar os dados.");
        }

        const dados = await resposta.json();
        const categorias = dados.categorias || [];

        if (window.categoryChartInstance) {
            window.categoryChartInstance.destroy();
        }

        window.categoryChartInstance = new Chart(elemento, {
            type: "doughnut",

            data: {
                labels: categorias.map(
                    item => item.categoria
                ),

                datasets: [{
                    data: categorias.map(
                        item => item.quantidade
                    ),

                    borderWidth: 2
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,

                plugins: {
                    legend: {
                        position: "bottom"
                    }
                }
            }
        });

    } catch (erro) {
        console.error("Erro ao carregar dashboard:", erro);
    }
}

document.addEventListener("DOMContentLoaded", carregarDashboard);
