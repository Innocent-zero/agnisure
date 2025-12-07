"""
AgriInsure ML Training (Fixed & Improved)
- Trains Regional Risk, Farm Level, and Fraud Detection models
- Fixes data-leakage, feature mismatches, unrealistic synthetic data
- Adds cross-validation, permutation importance, better fraud scoring
- Saves models with metadata and versioning

Run:
    python agriinsure_ml_train_fixed.py
"""

import os
import json
import math
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, IsolationForest
from sklearn.model_selection import train_test_split, cross_val_score, KFold
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.inspection import permutation_importance
import joblib
import logging

# -------------------- Logging --------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agriinsure_ml")

# -------------------- Models / Utilities --------------------
class ModelBundle:
    """Helper to save model + scaler + metadata"""
    def __init__(self, model, scaler, feature_names):
        self.model = model
        self.scaler = scaler
        self.feature_names = feature_names

    def save(self, filepath: str, extra_metadata: dict = None):
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        metadata = {
            "saved_at": datetime.utcnow().isoformat() + "Z",
            "feature_names": self.feature_names,
        }
        if extra_metadata:
            metadata.update(extra_metadata)
        payload = {
            "model": self.model,
            "scaler": self.scaler,
            "metadata": metadata
        }
        joblib.dump(payload, filepath)
        logger.info("Saved model bundle to %s", filepath)


# -------------------- Regional Risk Model --------------------
class RegionalRiskModel:
    def __init__(self, random_state=42):
        self.model = GradientBoostingRegressor(n_estimators=200, max_depth=5, learning_rate=0.05, random_state=random_state)
        self.scaler = StandardScaler()
        self.feature_names = None

    def prepare_features(self, data: pd.DataFrame) -> pd.DataFrame:
        # Select features expected to influence regional risk; ensure they exist
        df = pd.DataFrame()
        df['rainfall'] = data['rainfall']
        df['temperature'] = data['temperature']
        df['humidity'] = data['humidity']
        df['rainfall_deviation'] = data['rainfall'] - data['rainfall'].mean()
        df['soil_quality'] = data['soil_quality_score']
        df['ph'] = data['ph']
        df['organic_carbon'] = data['organic_carbon']
        df['drought_risk'] = data['drought_risk']
        df['flood_risk'] = data['flood_risk']
        df['pest_risk'] = data['pest_pressure']
        df['mean_ndvi'] = data['mean_ndvi']
        df['ndvi_std'] = data['ndvi_std']
        self.feature_names = df.columns.tolist()
        return df

    def train(self, X: pd.DataFrame, y: np.ndarray, cv_folds: int = 5):
        # Split THEN scale to prevent leakage
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)

        logger.info("Training RegionalRiskModel on %d samples", X_train.shape[0])
        self.model.fit(X_train_scaled, y_train)

        # Evaluation
        y_pred = self.model.predict(X_test_scaled)
        mse = mean_squared_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)

        # Cross-validation for robustness
        kf = KFold(n_splits=cv_folds, shuffle=True, random_state=42)
        cv_scores = cross_val_score(self.model, self.scaler.transform(X), y, cv=kf, scoring='r2')

        # Permutation importance (more robust than built-in importance)
        perm = permutation_importance(self.model, X_test_scaled, y_test, n_repeats=10, random_state=42)
        feat_imp = pd.DataFrame({
            'feature': self.feature_names,
            'importance_mean': perm.importances_mean,
            'importance_std': perm.importances_std
        }).sort_values('importance_mean', ascending=False)

        logger.info("RegionalRisk - MSE: %.4f R2: %.4f", mse, r2)
        logger.info("RegionalRisk - CV R2 mean: %.4f std: %.4f", cv_scores.mean(), cv_scores.std())

        return {
            'mse': float(mse),
            'r2': float(r2),
            'cv_r2_mean': float(cv_scores.mean()),
            'cv_r2_std': float(cv_scores.std()),
            'feature_importance': feat_imp.to_dict(orient='records')
        }

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled)


# -------------------- Farm Level Model --------------------
class FarmLevelModel:
    def __init__(self, random_state=42):
        self.model = RandomForestRegressor(n_estimators=200, max_depth=12, min_samples_split=5, random_state=random_state)
        self.scaler = StandardScaler()
        self.feature_names = None

    def prepare_features(self, data: pd.DataFrame) -> pd.DataFrame:
        df = pd.DataFrame()
        # Ensure availability and consistent names
        df['ndvi'] = data['ndvi']
        df['evi'] = data['evi']
        df['ndwi'] = data['ndwi']
        # SAVI derived if not present
        if 'savi' in data.columns:
            df['savi'] = data['savi']
        else:
            df['savi'] = data['ndvi'] * 0.9
        df['ndvi_trend'] = data['ndvi_trend']
        df['ndvi_variability'] = data['ndvi_std']
        df['soil_moisture'] = data['soil_moisture']
        df['water_holding_capacity'] = data['water_holding_capacity']
        df['soil_quality'] = data['soil_quality_score']
        df['temperature'] = data['temperature']
        df['rainfall'] = data['rainfall']
        df['humidity'] = data['humidity']
        df['farm_size'] = data.get('farm_size', pd.Series(np.full(len(data), 5.0)))
        df['irrigation_access'] = data.get('irrigation_access', pd.Series(np.full(len(data), 0.5)))
        self.feature_names = df.columns.tolist()
        return df

    def train(self, X: pd.DataFrame, y: np.ndarray, cv_folds: int = 5):
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)

        logger.info("Training FarmLevelModel on %d samples", X_train.shape[0])
        self.model.fit(X_train_scaled, y_train)

        y_pred = self.model.predict(X_test_scaled)
        mse = mean_squared_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)

        kf = KFold(n_splits=cv_folds, shuffle=True, random_state=42)
        cv_scores = cross_val_score(self.model, self.scaler.transform(X), y, cv=kf, scoring='r2')

        perm = permutation_importance(self.model, X_test_scaled, y_test, n_repeats=10, random_state=42)
        feat_imp = pd.DataFrame({
            'feature': self.feature_names,
            'importance_mean': perm.importances_mean,
            'importance_std': perm.importances_std
        }).sort_values('importance_mean', ascending=False)

        logger.info("FarmLevel - MSE: %.4f R2: %.4f", mse, r2)
        logger.info("FarmLevel - CV R2 mean: %.4f std: %.4f", cv_scores.mean(), cv_scores.std())

        return {
            'mse': float(mse),
            'r2': float(r2),
            'cv_r2_mean': float(cv_scores.mean()),
            'cv_r2_std': float(cv_scores.std()),
            'feature_importance': feat_imp.to_dict(orient='records')
        }

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X_scaled = self.scaler.transform(X)
        preds = self.model.predict(X_scaled)
        return np.clip(preds, 0, 100)


# -------------------- Fraud Detection Model --------------------
class FraudDetectionModel:
    def __init__(self, contamination=0.03, random_state=42):
        self.isolation_forest = IsolationForest(contamination=contamination, random_state=random_state)
        self.scaler = StandardScaler()
        self.feature_names = None

    def prepare_features(self, data: pd.DataFrame) -> pd.DataFrame:
        df = pd.DataFrame()
        df['claimed_loss'] = data['claimed_loss']
        df['expected_loss'] = data['expected_loss']
        df['loss_discrepancy'] = np.abs(data['claimed_loss'] - data['expected_loss'])
        df['current_ndvi'] = data['current_ndvi']
        df['historical_ndvi'] = data['historical_ndvi']
        df['ndvi_drop'] = data['historical_ndvi'] - data['current_ndvi']
        df['drought_risk'] = data['drought_risk']
        df['flood_risk'] = data['flood_risk']
        df['extreme_weather'] = ((data['drought_risk'] > 0.5) | (data['flood_risk'] > 0.5)).astype(float)
        df['days_since_event'] = data.get('days_since_event', pd.Series(np.full(len(data), 30)))
        df['response_time'] = data.get('response_time', pd.Series(np.full(len(data), 15)))
        df['previous_claims'] = data.get('previous_claims', pd.Series(np.zeros(len(data))))
        self.feature_names = df.columns.tolist()
        return df

    def train(self, X: pd.DataFrame):
        X_train, X_test = train_test_split(X, test_size=0.2, random_state=42)
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)

        logger.info("Training FraudDetectionModel on %d samples", X_train.shape[0])
        self.isolation_forest.fit(X_train_scaled)

        # Scores and predictions
        test_scores = self.isolation_forest.decision_function(X_test_scaled)
        test_preds = self.isolation_forest.predict(X_test_scaled)
        n_anomalies = (test_preds == -1).sum()
        anomaly_pct = n_anomalies / len(test_preds) * 100.0

        # Convert decision_function to a calibrated probability-like score using ranks
        # Lower decision_function -> more anomalous. We'll convert to percentile and invert.
        from scipy.stats import rankdata
        ranks = rankdata(-test_scores, method='average')  # higher rank => more anomalous
        fraud_prob = ranks / ranks.max()

        logger.info("Fraud Detection - anomalies on test: %d (%.2f%%)", n_anomalies, anomaly_pct)

        return {
            'n_anomalies': int(n_anomalies),
            'anomaly_pct': float(anomaly_pct),
            'fraud_prob_mean': float(fraud_prob.mean()),
            'fraud_prob_std': float(fraud_prob.std())
        }

    def predict_fraud_probability(self, X: pd.DataFrame) -> np.ndarray:
        X_scaled = self.scaler.transform(X)
        scores = self.isolation_forest.decision_function(X_scaled)
        from scipy.stats import rankdata
        ranks = rankdata(-scores, method='average')
        return ranks / ranks.max()


# -------------------- Synthetic Data Generator (improved realism) --------------------
def generate_synthetic_data(n_samples: int = 5000, random_state: int = 42) -> Dict[str, pd.DataFrame]:
    np.random.seed(random_state)

    # Create base correlated weather variables
    # latitude/longitude dependent seasonal signal could be added in real pipeline
    rainfall = np.random.gamma(shape=3.0, scale=20.0, size=n_samples)  # mm per period
    temperature = np.random.normal(25, 6, n_samples)
    humidity = np.clip(np.random.normal(60, 15, n_samples), 10, 100)

    # Soil properties - somewhat correlated with rainfall and vegetation
    soil_quality_score = np.clip(60 + (rainfall - rainfall.mean()) / 10 + np.random.normal(0, 8, n_samples), 10, 100)
    ph = np.clip(np.random.normal(6.5, 0.6, n_samples), 3.5, 9.0)
    organic_carbon = np.clip(np.random.gamma(2, 1.0, n_samples), 0.5, 50.0)
    water_holding_capacity = np.clip(0.15 + (soil_quality_score - 60)/1000 + np.random.normal(0, 0.02, n_samples), 0.05, 0.6)
    soil_moisture = np.clip(10 + rainfall * 0.2 + np.random.normal(0, 5, n_samples), 0, 100)

    # Vegetation indices correlate with soil and rainfall
    mean_ndvi = np.clip(0.2 + (soil_quality_score - 60)/200 + rainfall/600 + np.random.normal(0, 0.05, n_samples), 0.0, 0.95)
    ndvi_std = np.clip(np.random.gamma(2.0, 0.03, n_samples), 0.001, 0.25)
    ndvi = mean_ndvi + np.random.normal(0, ndvi_std)
    evi = np.clip(mean_ndvi * 0.9, 0.0, 0.95)
    ndwi = np.clip(mean_ndvi * 0.6 + soil_moisture * 0.002, 0.0, 0.9)
    ndvi_trend = np.random.binomial(1, p=np.clip(0.55 + (mean_ndvi - 0.4) * 0.2, 0.1, 0.9), size=n_samples)

    # Risk factors derived plausibly from weather and vegetation
    drought_risk = np.clip(1.0 - (rainfall / (rainfall.mean() + 1.0)), 0.0, 1.0)
    flood_risk = np.clip((rainfall - rainfall.mean()) / (rainfall.mean()*2.0), 0.0, 1.0)
    pest_pressure = np.clip((temperature - 20)/30 + (humidity - 50)/100 + (1 - mean_ndvi), 0.0, 1.0)

    # Farm characteristics
    farm_size = np.clip(np.random.gamma(2.0, 2.0, n_samples), 0.5, 200.0)
    irrigation_access = np.clip(np.random.beta(2.5, 2.0, n_samples), 0.0, 1.0)

    base = pd.DataFrame({
        'rainfall': rainfall,
        'temperature': temperature,
        'humidity': humidity,
        'soil_quality_score': soil_quality_score,
        'ph': ph,
        'organic_carbon': organic_carbon,
        'water_holding_capacity': water_holding_capacity,
        'soil_moisture': soil_moisture,
        'mean_ndvi': mean_ndvi,
        'ndvi_std': ndvi_std,
        'ndvi': ndvi,
        'evi': evi,
        'ndwi': ndwi,
        'ndvi_trend': ndvi_trend,
        'drought_risk': drought_risk,
        'flood_risk': flood_risk,
        'pest_pressure': pest_pressure,
        'farm_size': farm_size,
        'irrigation_access': irrigation_access
    })

    # Targets
    regional_risk = (
        drought_risk * 0.35 +
        flood_risk * 0.18 +
        pest_pressure * 0.2 +
        (1 - np.clip(rainfall / 250.0, 0, 1)) * 0.12 +
        (1 - mean_ndvi) * 0.15 +
        np.random.normal(0, 0.03, n_samples)
    )
    regional_risk = np.clip(regional_risk, 0.0, 1.0)

    farm_score = (
        mean_ndvi * 45 +
        evi * 25 +
        ndwi * 12 +
        ndvi_trend * 8 +
        (soil_moisture / 100.0) * 5 +
        irrigation_access * 3 +
        np.random.normal(0, 4.0, n_samples)
    )
    farm_score = np.clip(farm_score, 0.0, 100.0)

    # Fraud dataset
    fraud_df = base.copy()
    fraud_df['claimed_loss'] = np.random.uniform(5, 95, n_samples)
    fraud_df['expected_loss'] = (1 - mean_ndvi) * 100
    fraud_df['current_ndvi'] = mean_ndvi + np.random.normal(0, ndvi_std)
    fraud_df['historical_ndvi'] = fraud_df['current_ndvi'] + np.random.uniform(-0.15, 0.25, n_samples)
    fraud_df['previous_claims'] = np.random.poisson(0.5, n_samples)
    fraud_df['days_since_event'] = np.random.randint(1, 180, n_samples)
    fraud_df['response_time'] = np.random.randint(1, 30, n_samples)

    # Add targets to base copies
    reg_df = base.copy()
    reg_df['regional_risk'] = regional_risk

    farm_df = base.copy()
    farm_df['farm_score'] = farm_score

    return {
        'regional': reg_df,
        'farm': farm_df,
        'fraud': fraud_df
    }


# -------------------- Training Orchestration --------------------
def train_all_models(save_dir: str = 'models'):
    os.makedirs(save_dir, exist_ok=True)

    data = generate_synthetic_data(n_samples=6000)

    # Regional
    logger.info('Preparing Regional model data')
    regional_model = RegionalRiskModel()
    X_reg = regional_model.prepare_features(data['regional'])
    y_reg = data['regional']['regional_risk'].values
    metrics_reg = regional_model.train(X_reg, y_reg, cv_folds=5)
    bundle_reg = ModelBundle(regional_model.model, regional_model.scaler, regional_model.feature_names)
    bundle_reg.save(os.path.join(save_dir, 'regional_risk_model.bundle.pkl'), extra_metadata={"metrics": metrics_reg})

    # Farm
    logger.info('Preparing Farm model data')
    farm_model = FarmLevelModel()
    X_farm = farm_model.prepare_features(data['farm'])
    y_farm = data['farm']['farm_score'].values
    metrics_farm = farm_model.train(X_farm, y_farm, cv_folds=5)
    bundle_farm = ModelBundle(farm_model.model, farm_model.scaler, farm_model.feature_names)
    bundle_farm.save(os.path.join(save_dir, 'farm_level_model.bundle.pkl'), extra_metadata={"metrics": metrics_farm})

    # Fraud
    logger.info('Preparing Fraud model data')
    fraud_model = FraudDetectionModel(contamination=0.03)
    X_fraud = fraud_model.prepare_features(data['fraud'])
    metrics_fraud = fraud_model.train(X_fraud)
    bundle_fraud = ModelBundle(fraud_model.isolation_forest, fraud_model.scaler, fraud_model.feature_names)
    bundle_fraud.save(os.path.join(save_dir, 'fraud_detection_model.bundle.pkl'), extra_metadata={"metrics": metrics_fraud})

    # Save training metrics summary
    training_summary = {
        'training_date': datetime.utcnow().isoformat() + 'Z',
        'n_samples': len(data['regional']),
        'regional_metrics': metrics_reg,
        'farm_metrics': metrics_farm,
        'fraud_metrics': metrics_fraud
    }
    with open(os.path.join(save_dir, 'training_metrics.json'), 'w') as f:
        json.dump(training_summary, f, indent=2)

    logger.info('All models trained and saved to %s', save_dir)


if __name__ == '__main__':
    train_all_models()
