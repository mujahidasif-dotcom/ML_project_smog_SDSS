import numpy as np
from sklearn import metrics as sk


def regression(y, p, base):
    mae = sk.mean_absolute_error(y, p)
    denom = sk.mean_absolute_error(y, base)
    return dict(
        mae=mae,
        rmse=sk.root_mean_squared_error(y, p),
        r2=sk.r2_score(y, p) if len(y) > 1 else None,
        bias=np.mean(p - y),
        correlation=np.corrcoef(y, p)[0, 1] if np.std(p) * np.std(y) > 0 else None,
        skill=1 - mae / denom if denom else None,
    )


def classification(y, s, threshold):
    b = np.asarray(y) > 150
    pred = np.asarray(s) > threshold
    both = len(np.unique(b)) == 2
    return dict(
        accuracy=sk.accuracy_score(b, pred),
        precision=sk.precision_score(b, pred, zero_division=0),
        recall=sk.recall_score(b, pred, zero_division=0),
        f1=sk.f1_score(b, pred, zero_division=0),
        balanced=sk.balanced_accuracy_score(b, pred) if both else None,
        roc_auc=sk.roc_auc_score(b, s) if both else None,
        pr_auc=sk.average_precision_score(b, s) if both else None,
        confusion=sk.confusion_matrix(b, pred, labels=[False, True]).tolist(),
    )


def choose(y, p):
    b = np.asarray(y) > 150
    pred = np.asarray(p)[:, None] > np.arange(1, 100) / 100
    tp = (pred & b[:, None]).sum(axis=0)
    prec = tp / np.maximum(pred.sum(axis=0), 1)
    rec = tp / max(1, b.sum())
    return (
        1
        + max(
            range(99),
            key=lambda i: (
                prec[i] >= 0.8,
                rec[i]
                if prec[i] >= 0.8
                else 2 * tp[i] / max(1, pred[:, i].sum() + b.sum()),
                prec[i],
            ),
        )
    ) / 100
