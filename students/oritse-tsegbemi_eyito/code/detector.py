"""Detector architecture, checkpoint restoration and RGB inference."""

import numpy as np
import torch
from torchvision.models import ResNet18_Weights
from torchvision.models.detection import FasterRCNN, fasterrcnn_mobilenet_v3_large_fpn
from torchvision.models.detection.anchor_utils import AnchorGenerator
from torchvision.models.detection.backbone_utils import resnet_fpn_backbone
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor, TwoMLPHead


def build_mobilenet_detector(pretrained=True):
    """Transfer a COCO MobileNet detector to one vessel class and small boxes."""
    model = fasterrcnn_mobilenet_v3_large_fpn(
        weights="DEFAULT" if pretrained else None,
        weights_backbone=None,
        min_size=256,
        max_size=256,
        box_score_thresh=0.01,
        rpn_pre_nms_top_n_train=1000,
        rpn_post_nms_top_n_train=300,
        rpn_pre_nms_top_n_test=600,
        rpn_post_nms_top_n_test=200,
        box_detections_per_img=100,
    )
    original = model.roi_heads.box_predictor
    predictor = FastRCNNPredictor(original.cls_score.in_features, 2)
    if pretrained:
        # COCO category 9 is boat. Preserve its learned classifier/regressor as
        # the initial ship class instead of starting the output layer randomly.
        with torch.no_grad():
            predictor.cls_score.weight.copy_(original.cls_score.weight[[0, 9]])
            predictor.cls_score.bias.copy_(original.cls_score.bias[[0, 9]])
            predictor.bbox_pred.weight.copy_(
                torch.cat([original.bbox_pred.weight[:4], original.bbox_pred.weight[36:40]])
            )
            predictor.bbox_pred.bias.copy_(
                torch.cat([original.bbox_pred.bias[:4], original.bbox_pred.bias[36:40]])
            )
    model.roi_heads.box_predictor = predictor
    # Preserve 15 anchors/location so the pretrained RPN output dimensions match.
    model.rpn.anchor_generator = AnchorGenerator(((4, 8, 16, 32, 64),) * 3, ((0.5, 1.0, 2.0),) * 3)
    return model


def build_detector(pretrained=True):
    """ImageNet-pretrained ResNet18 with stride-4 FPN features for small ships.

    A smaller 512-unit ROI head keeps the full half-precision model below 50 MB.
    This is a transfer-learning detector; the RPN and detection heads are learned
    from the vessel annotations, while the backbone starts from ImageNet weights.
    """
    backbone = resnet_fpn_backbone(
        backbone_name="resnet18",
        weights=ResNet18_Weights.DEFAULT if pretrained else None,
        trainable_layers=3,
    )
    anchors = AnchorGenerator(((4,), (8,), (16,), (32,), (64,)), ((0.5, 1.0, 2.0),) * 5)
    head = TwoMLPHead(256 * 7 * 7, 512)
    predictor = FastRCNNPredictor(512, 2)
    return FasterRCNN(
        backbone,
        num_classes=None,
        min_size=256,
        max_size=256,
        rpn_anchor_generator=anchors,
        box_head=head,
        box_predictor=predictor,
        box_score_thresh=0.01,
        box_detections_per_img=100,
        rpn_pre_nms_top_n_train=1000,
        rpn_post_nms_top_n_train=300,
        rpn_pre_nms_top_n_test=600,
        rpn_post_nms_top_n_test=200,
    )


def load_detector(path, device=None):
    device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
    saved = torch.load(path, map_location="cpu", weights_only=True)
    if saved["architecture"] not in [
        "fasterrcnn_resnet18_fpn_small",
        "fasterrcnn_mobilenet_v3_large_fpn",
    ]:
        raise ValueError("Unsupported checkpoint architecture.")
    model = (
        build_detector(pretrained=False)
        if saved["architecture"] == "fasterrcnn_resnet18_fpn_small"
        else build_mobilenet_detector(pretrained=False)
    )
    model.load_state_dict(saved["state_dict"], strict=True)
    return model.to(device).eval(), device, saved["metrics"]


def predict_rgb(model, device, rgb, threshold=0.3):
    """Return x1,y1,x2,y2 boxes and scores in the supplied image pixel grid."""
    array = np.asarray(rgb)
    if array.ndim != 3 or array.shape[2] != 3 or array.dtype != np.uint8:
        raise ValueError("Expected an HxWx3 uint8 RGB image.")
    tensor = torch.from_numpy(array.copy()).permute(2, 0, 1).float().to(device) / 255
    model.eval()
    with torch.inference_mode():
        prediction = model([tensor])[0]
    keep = prediction["scores"] >= threshold
    return prediction["boxes"][keep].cpu().numpy(), prediction["scores"][keep].cpu().numpy()
