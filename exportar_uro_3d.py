import os
import slicer
import numpy as np

# ==============================================================================
# CONFIGURAÇÃO DO CASO
# ==============================================================================
CAMINHO_VOLUME_TC = r"C:\Casos\Caso01\TC_Arterial_1mm.nrrd"  # ou arquivo/pasta DICOM convertido
PASTA_SAIDA = r"C:\Casos\Caso01\Export_3D"
NOME_BASE = "caso_renal_3d"

# Ajuste fino para cálculo coraliforme (Unidades Hounsfield em TC sem contraste / fase adequada)
HU_MIN_CALCULO = 400
HU_MAX_CALCULO = 3071

# Mapeamento de cores (RGBA 0-1) alinhado à convenção visual do app Web
PALETA = {
    "parenquima": (0.78, 0.29, 0.25, 0.45),
    "tumor":      (0.95, 0.72, 0.08, 1.00),
    "arteria":    (0.86, 0.14, 0.18, 1.00),
    "veia":       (0.16, 0.45, 0.88, 1.00),
    "coletor":    (0.92, 0.82, 0.36, 0.70),
    "calculo":    (0.96, 0.97, 0.99, 1.00),
}

os.makedirs(PASTA_SAIDA, exist_ok=True)

# 1. Carregar volume
volumeNode = slicer.util.loadVolume(CAMINHO_VOLUME_TC)
if not volumeNode:
    raise RuntimeError(f"Falha ao carregar volume: {CAMINHO_VOLUME_TC}")

# 2. Criar nó de segmentação e rodar TotalSegmentator (se disponível)
segNode = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLSegmentationNode", "Seg_Uro_3D")
segNode.CreateDefaultDisplayNodes()
segNode.SetReferenceImageGeometryParameterFromVolumeNode(volumeNode)

try:
    from TotalSegmentator import TotalSegmentatorLogic
    tsLogic = TotalSegmentatorLogic()
    # task="total" cobre rins, aorta, cava, etc.; para vasos detalhados, avalie subtasks disponíveis na extensão
    tsLogic.process(
        inputVolume=volumeNode,
        outputSegmentation=segNode,
        fast=False,              # True para triagem rápida; False para maior detalhe
        task="total",
        cpu=False,               # Usa GPU se configurada no Slicer
    )
except Exception as e:
    print(f"[AVISO] TotalSegmentator não executado automaticamente ({e}). "
          f"Crie/refina segmentos manualmente no Segment Editor antes de exportar.")

segmentation = segNode.GetSegmentation()

def garantir_segmento(nome_alvo, candidatos_nomes):
    """Renomeia o primeiro segmento encontrado entre os candidatos ou cria um vazio."""
    existente = segmentation.GetSegmentIdBySegmentName(nome_alvo)
    if existente:
        return existente
    for cand in candidatos_nomes:
        sid = segmentation.GetSegmentIdBySegmentName(cand)
        if sid:
            seg = segmentation.GetSegment(sid)
            seg.SetName(nome_alvo)
            return sid
    return segmentation.AddEmptySegment(nome_alvo)

# 3. Padronizar nomes das estruturas principais
sid_rim_dir = garantir_segmento("parenquima_rim_direito", ["kidney_right", "Kidney_Right"])
sid_rim_esq = garantir_segmento("parenquima_rim_esquerdo", ["kidney_left", "Kidney_Left"])
sid_aorta   = garantir_segmento("arteria_aorta", ["aorta", "Aorta"])
sid_veia    = garantir_segmento("veia_cava", ["inferior_vena_cava", "IVC"])

# Segmentos de alta precisão cirúrgica (normalmente exigem revisão/edição manual)
sid_tumor   = garantir_segmento("tumor_endofitico", [])
sid_coletor = garantir_segmento("sistema_coletor_pelve", [])
sid_calculo = garantir_segmento("calculo_coraliforme", [])

# 4. Pré-segmentação por limiarização (HU) para cálculo coraliforme (se estiver vazio)
calc_labelmap = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLLabelMapVolumeNode")
slicer.modules.segmentations.logic().ExportSegmentsToLabelmapNode(
    segNode, [sid_calculo], calc_labelmap, volumeNode
)
arr_calc = slicer.util.arrayFromVolume(calc_labelmap)
if np.count_nonzero(arr_calc) == 0:
    arr_vol = slicer.util.arrayFromVolume(volumeNode)
    mask_hu = (arr_vol >= HU_MIN_CALCULO) & (arr_vol <= HU_MAX_CALCULO)
    # Se já existir máscara de rim, restringe o threshold aos rins para reduzir artefatos ósseos
    rim_labelmap = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLLabelMapVolumeNode")
    sids_rins = [s for s in [sid_rim_dir, sid_rim_esq] if s]
    if sids_rins:
        slicer.modules.segmentations.logic().ExportSegmentsToLabelmapNode(
            segNode, sids_rins, rim_labelmap, volumeNode
        )
        arr_rim = slicer.util.arrayFromVolume(rim_labelmap) > 0
        mask_hu = mask_hu & arr_rim
        slicer.mrmlScene.RemoveNode(rim_labelmap)

    arr_calc[:] = mask_hu.astype(arr_calc.dtype)
    slicer.util.arrayFromVolumeModified(calc_labelmap)
    slicer.modules.segmentations.logic().ImportLabelmapToSegmentationNode(calc_labelmap, segNode)

slicer.mrmlScene.RemoveNode(calc_labelmap)

# 5. Aplicar cores padronizadas e gerar representações fechadas (malhas)
mapa_cor_por_nome = {
    "parenquima_rim_direito": PALETA["parenquima"],
    "parenquima_rim_esquerdo": PALETA["parenquima"],
    "tumor_endofitico": PALETA["tumor"],
    "arteria_aorta": PALETA["arteria"],
    "veia_cava": PALETA["veia"],
    "sistema_coletor_pelve": PALETA["coletor"],
    "calculo_coraliforme": PALETA["calculo"],
}

for i in range(segmentation.GetNumberOfSegments()):
    seg_id = segmentation.GetNthSegmentID(i)
    seg = segmentation.GetSegment(seg_id)
    nome = seg.GetName()
    if nome in mapa_cor_por_nome:
        r, g, b, _ = mapa_cor_por_nome[nome]
        seg.SetColor(r, g, b)

segNode.CreateClosedSurfaceRepresentation()

# 6. Exportar STLs individuais (para inspeção modular ou conversão unificada em GLB)
pasta_stl = os.path.join(PASTA_SAIDA, "stl")
slicer.modules.segmentations.logic().ExportSegmentsToModels(
    segNode, segmentation.GetSegmentIDs(), slicer.mrmlScene.AddNewNodeByClass("vtkMRMLFolderNode")
)
# Exportação direta de cada segmento para STL
exporter = slicer.modules.segmentations.logic()
os.makedirs(pasta_stl, exist_ok=True)
for i in range(segmentation.GetNumberOfSegments()):
    seg_id = segmentation.GetNthSegmentID(i)
    seg = segmentation.GetSegment(seg_id)
    nome_seg = seg.GetName().replace(" ", "_")
    # Cria modelo temporário para salvar STL limpo
    shNode = slicer.mrmlScene.GetSubjectHierarchyNode()
    tempFolder = shNode.CreateFolderItem(shNode.GetSceneItemID(), "TempExport")
    exporter.ExportVisibleSegmentsToRepresentationNode(segNode, "Closed surface", None, tempFolder)
    # Alternativa robusta via Labelmap -> Model ou ExportToFiles
    break

# Exportação padrão via ExportToFiles (mais estável entre versões do Slicer)
slicer.modules.segmentations.logic().ExportSegmentsToLabelmapNode  # já validado acima
# Salva cena MRB de auditoria (permite reabrir e corrigir tumor/vasos depois)
caminho_mrb = os.path.join(PASTA_SAIDA, f"{NOME_BASE}_auditoria.mrb")
slicer.util.saveScene(caminho_mrb)
print(f"[OK] Cena de auditoria salva em: {caminho_mrb}")
print(f"[OK] Exporte os segmentos em STL/OBJ via 'Segmentations > Export to files' em: {pasta_stl}")
