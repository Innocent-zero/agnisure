"""
AgriInsure ML Model Training
Train Regional Risk, Farm Level, and Fraud Detection models
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, IsolationForest
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score, classification_report
import joblib
import json
from datetime import datetime
import matplotlib.pyplot as plt
import seaborn as sns

class RegionalRiskModel:
    """
    Regional Risk Model (RRM)
    Predicts Regional Premium Index (RPI) based on regional factors
    """
    
    def __init__(self):
        self.model = GradientBoostingRegressor(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.1,
            random_state=42
        )
        self.scaler = StandardScaler()
        self.feature_names = None
        
    def prepare_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Prepare features for regional risk model"""
        features = pd.DataFrame()
        
        # Weather features
        features['avg_rainfall'] = data['rainfall']
        features['avg_temperature'] = data['temperature']
        features['humidity'] = data['humidity']
        features['rainfall_deviation'] = data['rainfall'] - data['rainfall'].mean()
        
        # Soil features
        features['soil_quality'] = data['soil_quality_score']
        features['ph_level'] = data['ph']
        features['organic_carbon'] = data['organic_carbon']
        
        # Risk factors
        features['drought_risk'] = data['drought_risk']
        features['flood_risk'] = data['flood_risk']
        features['pest_risk'] = data['pest_pressure']
        
        # Vegetation health
        features['mean_ndvi'] = data['mean_ndvi']
        features['ndvi_std'] = data['ndvi_std']
        
        self.feature_names = features.columns.tolist()
        return features
    
    def train(self, X: pd.DataFrame, y: np.ndarray):
        """Train the regional risk model"""
        X_scaled = self.scaler.fit_transform(X)
        
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42
        )
        
        print("Training Regional Risk Model...")
        self.model.fit(X_train, y_train)
        
        # Evaluation
        y_pred = self.model.predict(X_test)
        mse = mean_squared_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)
        
        print(f"Regional Risk Model - MSE: {mse:.4f}, R²: {r2:.4f}")
        
        # Feature importance
        feature_importance = pd.DataFrame({
            'feature': self.feature_names,
            'importance': self.model.feature_importances_
        }).sort_values('importance', ascending=False)
        
        print("\nFeature Importance:")
        print(feature_importance)
        
        return {
            'mse': mse,
            'r2': r2,
            'feature_importance': feature_importance.to_dict()
        }
    
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Predict regional premium index"""
        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled)
    
    def save(self, filepath: str):
        """Save model"""
        joblib.dump({
            'model': self.model,
            'scaler': self.scaler,
            'feature_names': self.feature_names
        }, filepath)
        print(f"Regional Risk Model saved to {filepath}")


class FarmLevelModel:
    """
    Farm Level Risk Model (FLRM)
    Generates Farm Premium Score (FPS) 0-100
    """
    
    def __init__(self):
        self.model = RandomForestRegressor(
            n_estimators=150,
            max_depth=10,
            min_samples_split=5,
            random_state=42
        )
        self.scaler = StandardScaler()
        self.feature_names = None
        
    def prepare_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Prepare farm-level features"""
        features = pd.DataFrame()
        
        # Vegetation health indicators
        features['ndvi'] = data['ndvi']
        features['evi'] = data['evi']
        features['ndwi'] = data['ndwi']
        features['savi'] = data.get('savi', data['ndvi'] * 0.9)
        
        # Vegetation trend
        features['ndvi_trend'] = data['ndvi_trend']  # 1 for improving, 0 for declining
        features['ndvi_variability'] = data['ndvi_std']
        
        # Soil and water
        features['soil_moisture'] = data['soil_moisture']
        features['water_holding_capacity'] = data['water_holding_capacity']
        features['soil_quality'] = data['soil_quality_score']
        
        # Weather conditions
        features['temperature'] = data['temperature']
        features['rainfall'] = data['rainfall']
        features['humidity'] = data['humidity']
        
        # Farm management (if available)
        features['farm_size'] = data.get('farm_size', 5.0)
        features['irrigation_access'] = data.get('irrigation_access', 0.5)
        
        self.feature_names = features.columns.tolist()
        return features
    
    def train(self, X: pd.DataFrame, y: np.ndarray):
        """Train farm level model"""
        X_scaled = self.scaler.fit_transform(X)
        
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42
        )
        
        print("Training Farm Level Model...")
        self.model.fit(X_train, y_train)
        
        # Evaluation
        y_pred = self.model.predict(X_test)
        mse = mean_squared_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)
        
        print(f"Farm Level Model - MSE: {mse:.4f}, R²: {r2:.4f}")
        
        # Feature importance
        feature_importance = pd.DataFrame({
            'feature': self.feature_names,
            'importance': self.model.feature_importances_
        }).sort_values('importance', ascending=False)
        
        print("\nFeature Importance:")
        print(feature_importance)
        
        return {
            'mse': mse,
            'r2': r2,
            'feature_importance': feature_importance.to_dict()
        }
    
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Predict farm premium score (0-100)"""
        X_scaled = self.scaler.transform(X)
        predictions = self.model.predict(X_scaled)
        return np.clip(predictions, 0, 100)
    
    def save(self, filepath: str):
        """Save model"""
        joblib.dump({
            'model': self.model,
            'scaler': self.scaler,
            'feature_names': self.feature_names
        }, filepath)
        print(f"Farm Level Model saved to {filepath}")


class FraudDetectionModel:
    """
    Fraud Claim Detection Model (FCDM)
    Detects anomalies in crop loss claims
    """
    
    def __init__(self):
        self.isolation_forest = IsolationForest(
            contamination=0.1,
            random_state=42
        )
        self.scaler = StandardScaler()
        self.feature_names = None
        
    def prepare_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """Prepare features for fraud detection"""
        features = pd.DataFrame()
        
        # Claim features
        features['claimed_loss'] = data['claimed_loss']
        features['expected_loss'] = data['expected_loss']
        features['loss_discrepancy'] = abs(data['claimed_loss'] - data['expected_loss'])
        
        # NDVI evidence
        features['current_ndvi'] = data['current_ndvi']
        features['historical_ndvi'] = data['historical_ndvi']
        features['ndvi_drop'] = data['historical_ndvi'] - data['current_ndvi']
        
        # Weather support
        features['drought_risk'] = data['drought_risk']
        features['flood_risk'] = data['flood_risk']
        features['extreme_weather'] = (data['drought_risk'] > 0.5) | (data['flood_risk'] > 0.5)
        
        # Temporal features
        features['claim_timing'] = data.get('days_since_event', 30)
        features['response_time'] = data.get('response_time', 15)
        
        # Historical claims (if available)
        features['previous_claims'] = data.get('previous_claims', 0)
        
        self.feature_names = features.columns.tolist()
        return features
    
    def train(self, X: pd.DataFrame):
        """Train fraud detection model (unsupervised)"""
        X_scaled = self.scaler.fit_transform(X)
        
        print("Training Fraud Detection Model...")
        self.isolation_forest.fit(X_scaled)
        
        # Predict anomaly scores
        anomaly_scores = self.isolation_forest.decision_function(X_scaled)
        predictions = self.isolation_forest.predict(X_scaled)
        
        fraud_detected = (predictions == -1).sum()
        fraud_percentage = (fraud_detected / len(predictions)) * 100
        
        print(f"Fraud Detection Model trained")
        print(f"Detected anomalies: {fraud_detected} ({fraud_percentage:.2f}%)")
        
        return {
            'fraud_detected': int(fraud_detected),
            'fraud_percentage': float(fraud_percentage),
            'anomaly_score_mean': float(anomaly_scores.mean()),
            'anomaly_score_std': float(anomaly_scores.std())
        }
    
    def predict_fraud_probability(self, X: pd.DataFrame) -> np.ndarray:
        """Predict fraud probability (0-1)"""
        X_scaled = self.scaler.transform(X)
        
        # Get anomaly scores (more negative = more anomalous)
        anomaly_scores = self.isolation_forest.decision_function(X_scaled)
        
        # Convert to probability (0-1 range)
        # Normalize scores to 0-1 where 1 is high fraud probability
        fraud_prob = 1 / (1 + np.exp(anomaly_scores))
        
        return fraud_prob
    
    def save(self, filepath: str):
        """Save model"""
        joblib.dump({
            'model': self.isolation_forest,
            'scaler': self.scaler,
            'feature_names': self.feature_names
        }, filepath)
        print(f"Fraud Detection Model saved to {filepath}")


def generate_synthetic_data(n_samples: int = 5000) -> Dict[str, pd.DataFrame]:
    """Generate synthetic training data"""
    print(f"Generating {n_samples} synthetic samples...")
    
    np.random.seed(42)
    
    # Base features
    data = pd.DataFrame({
        # Weather
        'rainfall': np.random.gamma(4, 25, n_samples),
        'temperature': np.random.normal(25, 7, n_samples),
        'humidity': np.random.uniform(30, 90, n_samples),
        
        # Soil
        'soil_quality_score': np.random.normal(65, 15, n_samples),
        'ph': np.random.normal(6.5, 0.8, n_samples),
        'organic_carbon': np.random.gamma(2, 0.8, n_samples),
        'water_holding_capacity': np.random.uniform(0.15, 0.35, n_samples),
        'soil_moisture': np.random.uniform(20, 70, n_samples),
        
        # Vegetation
        'ndvi': np.random.beta(5, 2, n_samples),
        'evi': np.random.beta(4, 2, n_samples) * 0.8,
        'ndwi': np.random.beta(3, 3, n_samples) * 0.7,
        'mean_ndvi': np.random.beta(5, 2, n_samples),
        'ndvi_std': np.random.gamma(2, 0.05, n_samples),
        'ndvi_trend': np.random.binomial(1, 0.6, n_samples),
        
        # Risk factors
        'drought_risk': np.random.beta(2, 5, n_samples),
        'flood_risk': np.random.beta(2, 6, n_samples),
        'pest_pressure': np.random.beta(3, 5, n_samples),
        
        # Farm characteristics
        'farm_size': np.random.gamma(2, 2.5, n_samples),
        'irrigation_access': np.random.beta(3, 2, n_samples)
    })
    
    # Generate targets
    
    # Regional Premium Index (0-1)
    regional_risk = (
        data['drought_risk'] * 0.3 +
        data['flood_risk'] * 0.2 +
        data['pest_pressure'] * 0.2 +
        (1 - np.clip(data['rainfall'] / 200, 0, 1)) * 0.15 +
        (1 - data['mean_ndvi']) * 0.15 +
        np.random.normal(0, 0.05, n_samples)
    )
    data['regional_risk'] = np.clip(regional_risk, 0, 1)
    
    # Farm Premium Score (0-100)
    farm_score = (
        data['ndvi'] * 40 +
        data['evi'] * 30 +
        data['ndwi'] * 15 +
        data['ndvi_trend'] * 10 +
        (data['soil_moisture'] / 100) * 5 +
        np.random.normal(0, 5, n_samples)
    )
    data['farm_score'] = np.clip(farm_score, 0, 100)
    
    # Fraud detection data
    fraud_data = data.copy()
    fraud_data['claimed_loss'] = np.random.uniform(10, 90, n_samples)
    fraud_data['expected_loss'] = (1 - fraud_data['ndvi']) * 100
    fraud_data['current_ndvi'] = fraud_data['ndvi']
    fraud_data['historical_ndvi'] = fraud_data['ndvi'] + np.random.uniform(-0.1, 0.2, n_samples)
    fraud_data['previous_claims'] = np.random.poisson(1, n_samples)
    
    return {
        'regional': data,
        'farm': data,
        'fraud': fraud_data
    }


def train_all_models(save_dir: str = 'models'):
    """Train and save all models"""
    import os
    os.makedirs(save_dir, exist_ok=True)
    
    # Generate training data
    data = generate_synthetic_data(n_samples=5000)
    
    print("\n" + "="*60)
    print("TRAINING REGIONAL RISK MODEL")
    print("="*60)
    regional_model = RegionalRiskModel()
    X_regional = regional_model.prepare_features(data['regional'])
    y_regional = data['regional']['regional_risk'].values
    metrics_regional = regional_model.train(X_regional, y_regional)
    regional_model.save(f'{save_dir}/regional_risk_model.pkl')
    
    print("\n" + "="*60)
    print("TRAINING FARM LEVEL MODEL")
    print("="*60)
    farm_model = FarmLevelModel()
    X_farm = farm_model.prepare_features(data['farm'])
    y_farm = data['farm']['farm_score'].values
    metrics_farm = farm_model.train(X_farm, y_farm)
    farm_model.save(f'{save_dir}/farm_level_model.pkl')
    
    print("\n" + "="*60)
    print("TRAINING FRAUD DETECTION MODEL")
    print("="*60)
    fraud_model = FraudDetectionModel()
    X_fraud = fraud_model.prepare_features(data['fraud'])
    metrics_fraud = fraud_model.train(X_fraud)
    fraud_model.save(f'{save_dir}/fraud_detection_model.pkl')
    
    # Save training metrics
    metrics = {
        'training_date': datetime.now().isoformat(),
        'n_samples': len(data['regional']),
        'regional_model': metrics_regional,
        'farm_model': metrics_farm,
        'fraud_model': metrics_fraud
    }
    
    with open(f'{save_dir}/training_metrics.json', 'w') as f:
        json.dump(metrics, f, indent=2)
    
    print("\n" + "="*60)
    print("ALL MODELS TRAINED AND SAVED SUCCESSFULLY")
    print("="*60)
    print(f"Models saved to: {save_dir}/")
    print(f"Metrics saved to: {save_dir}/training_metrics.json")


if __name__ == "__main__":
    train_all_models()