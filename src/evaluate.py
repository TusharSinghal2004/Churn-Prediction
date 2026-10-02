import pandas as pd
import numpy as np
import os
import joblib
import json
import matplotlib.pyplot as plt
from sklearn.metrics import (roc_curve, auc, precision_recall_curve, 
                             confusion_matrix, ConfusionMatrixDisplay)
from sklearn.calibration import calibration_curve

def evaluate_model(test_path, model_dir):
    print("Loading test data and model...")
    test_df = pd.read_csv(test_path)
    
    test_df = pd.get_dummies(test_df, columns=['channel'], dummy_na=False)
    
    model_path = os.path.join(model_dir, 'xgboost_churn_model.pkl')
    features_path = os.path.join(model_dir, 'feature_columns.pkl')
    
    model = joblib.load(model_path)
    features = joblib.load(features_path)
    
    # Align features
    for c in features:
        if c not in test_df.columns:
            test_df[c] = 0
    X_test = test_df[features]
    y_test = test_df['is_churned']
    
    preds = model.predict_proba(X_test)[:, 1]
    
    # 1. ROC Curve
    fpr, tpr, _ = roc_curve(y_test, preds)
    roc_auc = auc(fpr, tpr)
    
    plt.figure()
    plt.plot(fpr, tpr, label=f'ROC curve (area = {roc_auc:.2f})')
    plt.plot([0, 1], [0, 1], 'k--')
    plt.xlabel('False Positive Rate')
    plt.ylabel('True Positive Rate')
    plt.title('Receiver Operating Characteristic')
    plt.legend(loc="lower right")
    plt.savefig(os.path.join(model_dir, 'roc_curve.png'))
    plt.close()
    
    # 2. PR Curve
    precision, recall, thresholds = precision_recall_curve(y_test, preds)
    pr_auc = auc(recall, precision)
    
    plt.figure()
    plt.plot(recall, precision, label=f'PR curve (area = {pr_auc:.2f})')
    plt.xlabel('Recall')
    plt.ylabel('Precision')
    plt.title('Precision-Recall Curve')
    plt.legend(loc="lower left")
    plt.savefig(os.path.join(model_dir, 'pr_curve.png'))
    plt.close()
    
    # Precision/Recall at multiple thresholds
    thresholds_to_check = [0.3, 0.5, 0.7, 0.9]
    print("\nMetrics at specific thresholds:")
    for thresh in thresholds_to_check:
        idx = np.abs(thresholds - thresh).argmin()
        if idx < len(precision):
            print(f"Threshold {thresh:.2f}: Precision={precision[idx]:.4f}, Recall={recall[idx]:.4f}")
            
    # Operating Threshold Recommendation: e.g., 0.5
    op_thresh = 0.5
    y_pred_op = (preds >= op_thresh).astype(int)
    cm = confusion_matrix(y_test, y_pred_op)
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=['Retained', 'Churned'])
    disp.plot(cmap=plt.cm.Blues)
    plt.title(f'Confusion Matrix (Threshold = {op_thresh})')
    plt.savefig(os.path.join(model_dir, 'confusion_matrix.png'))
    plt.close()
    
    # Calibration Curve
    prob_true, prob_pred = calibration_curve(y_test, preds, n_bins=10)
    plt.figure()
    plt.plot(prob_pred, prob_true, marker='o', label='XGBoost')
    plt.plot([0, 1], [0, 1], 'k--', label='Perfectly calibrated')
    plt.xlabel('Mean predicted probability')
    plt.ylabel('Fraction of positives')
    plt.title('Calibration Curve')
    plt.legend()
    plt.savefig(os.path.join(model_dir, 'calibration_curve.png'))
    plt.close()
    
    print("\nEvaluation artifacts saved to models/")

if __name__ == "__main__":
    evaluate_model(
        test_path=os.path.join(os.path.dirname(__file__), "..", "data", "test.csv"),
        model_dir=os.path.join(os.path.dirname(__file__), "..", "models")
    )
