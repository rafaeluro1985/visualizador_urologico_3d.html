# Visualizador Urológico 3D (Planejamento e Educação)

Ferramenta leve em arquivo único HTML/JS para visualização interativa de modelos 3D urológicos (`.glb`/`.gltf` e `.stl`), acompanhada de automação base para o **3D Slicer** (segmentação inicial via *TotalSegmentator* + padronização de saída).

## Princípio de Segurança (LGPD e Sigilo)
- **Este repositório armazena apenas código e templates.**
- **Nunca comite** exames (`.dcm`, `.nii`, `.nrrd`), cenas (`.mrb`) ou malhas (`.stl`, `.glb`) de pacientes reais.
- O processamento do visualizador ocorre **100% no navegador (*client-side*)**, sem envio de arquivos para servidores.

## Estrutura Recomendada
```text
.
├── visualizador_urologico_3d.html   # App web 3D (camadas, transparência, modo paciente)
├── scripts/
│   ├── exportar_uro_3d.py           # Automação/padronização no 3D Slicer
│   └── consolidar_glb.py            # Consolidação opcional de STLs em GLB
├── demo/                            # Opcional: apenas malha sintética/fictícia
├── .gitignore
└── README.md
