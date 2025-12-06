"""
AgriInsure Result Visualization
Generate comprehensive reports and visualizations
"""

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
from datetime import datetime
import json
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import io

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (12, 6)


class ResultVisualizer:
    """Generate visualizations for farm analysis results"""
    
    def __init__(self):
        self.colors = {
            'primary': '#059669',    # Green
            'success': '#10B981',
            'warning': '#F59E0B',
            'danger': '#EF4444',
            'info': '#3B82F6'
        }
    
    def plot_ndvi_timeseries(self, historical_data: list, save_path: str = None):
        """Plot NDVI time series"""
        fig, ax = plt.subplots(figsize=(12, 5))
        
        dates = [d['date'] for d in historical_data]
        ndvi_values = [d['ndvi'] for d in historical_data]
        
        ax.plot(dates, ndvi_values, marker='o', linewidth=2, 
                color=self.colors['primary'], label='NDVI')
        ax.fill_between(range(len(dates)), ndvi_values, alpha=0.3, 
                        color=self.colors['primary'])
        
        # Add threshold lines
        ax.axhline(y=0.6, color=self.colors['success'], 
                  linestyle='--', label='Healthy (>0.6)')
        ax.axhline(y=0.3, color=self.colors['warning'], 
                  linestyle='--', label='At Risk (<0.3)')
        
        ax.set_xlabel('Date', fontsize=12)
        ax.set_ylabel('NDVI Value', fontsize=12)
        ax.set_title('NDVI Time Series Analysis', fontsize=14, fontweight='bold')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        return fig
    
    def plot_risk_breakdown(self, risk_factors: dict, save_path: str = None):
        """Plot risk factor breakdown"""
        fig, ax = plt.subplots(figsize=(10, 6))
        
        factors = list(risk_factors.keys())
        values = [risk_factors[f] * 100 for f in factors]
        
        colors_map = [
            self.colors['danger'] if v > 50 else 
            self.colors['warning'] if v > 30 else 
            self.colors['success'] 
            for v in values
        ]
        
        bars = ax.barh(factors, values, color=colors_map)
        
        # Add value labels
        for i, (bar, val) in enumerate(zip(bars, values)):
            ax.text(val + 2, i, f'{val:.1f}%', 
                   va='center', fontweight='bold')
        
        ax.set_xlabel('Risk Level (%)', fontsize=12)
        ax.set_title('Risk Factor Breakdown', fontsize=14, fontweight='bold')
        ax.set_xlim(0, 100)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        return fig
    
    def plot_vegetation_indices(self, indices: dict, save_path: str = None):
        """Plot vegetation indices comparison"""
        fig, ax = plt.subplots(figsize=(10, 6))
        
        index_names = list(indices.keys())
        values = list(indices.values())
        
        # Create color gradient
        colors_list = plt.cm.Greens(np.linspace(0.4, 0.9, len(index_names)))
        
        bars = ax.bar(index_names, values, color=colors_list, edgecolor='black')
        
        # Add value labels
        for bar, val in zip(bars, values):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{val:.3f}', ha='center', va='bottom', fontweight='bold')
        
        ax.set_ylabel('Index Value', fontsize=12)
        ax.set_title('Vegetation Health Indices', fontsize=14, fontweight='bold')
        ax.set_ylim(0, 1)
        ax.grid(axis='y', alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        return fig
    
    def plot_weather_metrics(self, weather_data: dict, save_path: str = None):
        """Plot weather metrics"""
        fig, axes = plt.subplots(2, 2, figsize=(12, 10))
        
        # Temperature
        axes[0, 0].bar(['Temperature'], [weather_data['temperature']], 
                      color=self.colors['danger'])
        axes[0, 0].set_ylabel('°C')
        axes[0, 0].set_title('Temperature')
        axes[0, 0].set_ylim(0, 50)
        
        # Rainfall
        axes[0, 1].bar(['Rainfall'], [weather_data['rainfall']], 
                      color=self.colors['info'])
        axes[0, 1].set_ylabel('mm')
        axes[0, 1].set_title('Annual Rainfall')
        axes[0, 1].set_ylim(0, 300)
        
        # Humidity
        axes[1, 0].bar(['Humidity'], [weather_data['humidity']], 
                      color=self.colors['primary'])
        axes[1, 0].set_ylabel('%')
        axes[1, 0].set_title('Humidity')
        axes[1, 0].set_ylim(0, 100)
        
        # Soil Moisture
        axes[1, 1].bar(['Soil Moisture'], [weather_data['soil_moisture']], 
                      color='brown')
        axes[1, 1].set_ylabel('%')
        axes[1, 1].set_title('Soil Moisture')
        axes[1, 1].set_ylim(0, 100)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        return fig
    
    def plot_premium_calculation(self, premium_data: dict, save_path: str = None):
        """Plot premium calculation breakdown"""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
        
        # Premium breakdown
        components = ['Base Premium', 'Risk Adjustment', 'Discount', 'Final Premium']
        values = [
            float(premium_data['base_premium']),
            float(premium_data['base_premium']) * float(premium_data['risk_adjustment']) / 100,
            -float(premium_data['base_premium']) * float(premium_data['discount']) / 100,
            float(premium_data['final_premium'])
        ]
        
        colors_list = [self.colors['info'], self.colors['warning'], 
                      self.colors['success'], self.colors['primary']]
        
        bars = ax1.bar(components, values, color=colors_list)
        ax1.set_ylabel('Amount (₹)', fontsize=12)
        ax1.set_title('Premium Calculation Breakdown', fontsize=14, fontweight='bold')
        ax1.tick_params(axis='x', rotation=45)
        
        # Add value labels
        for bar, val in zip(bars, values):
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height,
                    f'₹{abs(val):.0f}', ha='center', 
                    va='bottom' if val > 0 else 'top', fontweight='bold')
        
        # Risk vs Score comparison
        metrics = ['Farm Score', 'Regional Risk']
        scores = [float(premium_data['farm_score']), 
                 float(premium_data['regional_risk'])]
        
        ax2.barh(metrics, scores, color=[self.colors['success'], self.colors['danger']])
        ax2.set_xlabel('Score/Risk (%)', fontsize=12)
        ax2.set_title('Risk Assessment', fontsize=14, fontweight='bold')
        ax2.set_xlim(0, 100)
        
        # Add value labels
        for i, (metric, score) in enumerate(zip(metrics, scores)):
            ax2.text(score + 2, i, f'{score:.1f}', va='center', fontweight='bold')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        return fig


class PDFReportGenerator:
    """Generate PDF reports for farm analysis"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#059669'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        
    def generate_report(self, result: dict, output_path: str):
        """Generate comprehensive PDF report"""
        doc = SimpleDocTemplate(output_path, pagesize=A4)
        story = []
        
        # Title
        title = Paragraph("AgriInsure Farm Analysis Report", self.title_style)
        story.append(title)
        story.append(Spacer(1, 0.3*inch))
        
        # Report metadata
        metadata = [
            ["Report ID:", f"RPT_{datetime.now().strftime('%Y%m%d_%H%M%S')}"],
            ["Generated:", datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
            ["Service Type:", result['service_type'].upper()],
            ["Location:", f"Lat: {result.get('location', {}).get('lat', 'N/A')}, "
                        f"Lon: {result.get('location', {}).get('lon', 'N/A')}"]
        ]
        
        metadata_table = Table(metadata, colWidths=[2*inch, 4*inch])
        metadata_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.grey),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(metadata_table)
        story.append(Spacer(1, 0.5*inch))
        
        # Main results section
        if result['service_type'] == 'lending':
            story.extend(self._lending_section(result))
        elif result['service_type'] == 'claim':
            story.extend(self._claim_section(result))
        elif result['service_type'] == 'premium':
            story.extend(self._premium_section(result))
        
        # Build PDF
        doc.build(story)
        print(f"PDF report generated: {output_path}")
    
    def _lending_section(self, result: dict) -> list:
        """Generate lending approval section"""
        elements = []
        
        # Decision
        decision_style = ParagraphStyle(
            'Decision',
            parent=self.styles['Heading2'],
            fontSize=18,
            textColor=colors.green if result.get('approved') else colors.red,
            spaceAfter=20,
            alignment=TA_CENTER
        )
        
        decision = Paragraph(
            "LOAN APPROVED ✓" if result.get('approved') else "REQUIRES REVIEW ⚠",
            decision_style
        )
        elements.append(decision)
        elements.append(Spacer(1, 0.3*inch))
        
        # Scores
        scores_data = [
            ["Metric", "Value", "Status"],
            ["Credit Score", f"{result.get('credit_score', 0):.2f}", 
             "Good" if float(result.get('credit_score', 0)) > 60 else "Fair"],
            ["Farm Score", f"{result.get('farm_score', 0):.2f}", 
             "Excellent" if float(result.get('farm_score', 0)) > 70 else "Good"],
            ["Approval Probability", f"{result.get('approval_probability', 0)*100:.1f}%",
             "High" if result.get('approval_probability', 0) > 0.7 else "Moderate"]
        ]
        
        scores_table = Table(scores_data, colWidths=[2*inch, 1.5*inch, 1.5*inch])
        scores_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#059669')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(scores_table)
        
        return elements
    
    def _claim_section(self, result: dict) -> list:
        """Generate claim verification section"""
        elements = []
        
        # Decision
        decision_style = ParagraphStyle(
            'Decision',
            parent=self.styles['Heading2'],
            fontSize=18,
            textColor=colors.green if result.get('valid') else colors.orange,
            spaceAfter=20,
            alignment=TA_CENTER
        )
        
        decision = Paragraph(
            "CLAIM VERIFIED ✓" if result.get('valid') else "REQUIRES INSPECTION ⚠",
            decision_style
        )
        elements.append(decision)
        elements.append(Spacer(1, 0.3*inch))
        
        # Claim details
        claim_data = [
            ["Metric", "Value"],
            ["Claimed Loss", f"{result.get('claimed_loss', 0):.2f}%"],
            ["Expected Loss", f"{result.get('expected_loss', 0):.2f}%"],
            ["Fraud Score", f"{result.get('fraud_score', 0):.2f}%"],
            ["Validity Confidence", f"{result.get('probability', 0)*100:.1f}%"]
        ]
        
        claim_table = Table(claim_data, colWidths=[3*inch, 2*inch])
        claim_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#059669')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(claim_table)
        
        return elements
    
    def _premium_section(self, result: dict) -> list:
        """Generate premium calculation section"""
        elements = []
        
        # Final premium
        premium_style = ParagraphStyle(
            'Premium',
            parent=self.styles['Heading2'],
            fontSize=20,
            textColor=colors.HexColor('#059669'),
            spaceAfter=20,
            alignment=TA_CENTER
        )
        
        premium = Paragraph(
            f"Annual Premium: ₹{result.get('final_premium', 0):.2f}",
            premium_style
        )
        elements.append(premium)
        elements.append(Spacer(1, 0.3*inch))
        
        # Breakdown
        breakdown_data = [
            ["Component", "Amount (₹)"],
            ["Base Premium", f"{result.get('base_premium', 0):.2f}"],
            ["Risk Adjustment", f"+{result.get('risk_adjustment', 0):.2f}%"],
            ["Discount", f"-{result.get('discount', 0):.0f}%"],
            ["Final Premium", f"{result.get('final_premium', 0):.2f}"]
        ]
        
        breakdown_table = Table(breakdown_data, colWidths=[3*inch, 2*inch])
        breakdown_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#059669')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('BACKGROUND', (0, -1), (-1, -1), colors.lightgrey),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ]))
        elements.append(breakdown_table)
        
        return elements


if __name__ == "__main__":
    # Example usage
    visualizer = ResultVisualizer()
    
    # Sample data
    historical_ndvi = [
        {'date': f'2024-{i:02d}', 'ndvi': 0.45 + 0.2 * np.sin(i * np.pi / 6)}
        for i in range(1, 13)
    ]
    
    risk_factors = {
        'drought': 0.35,
        'flood': 0.15,
        'pest': 0.25,
        'temperature': 0.20
    }
    
    indices = {
        'NDVI': 0.65,
        'EVI': 0.52,
        'NDWI': 0.38,
        'SAVI': 0.58
    }
    
    # Generate visualizations
    visualizer.plot_ndvi_timeseries(historical_ndvi, 'ndvi_timeseries.png')
    visualizer.plot_risk_breakdown(risk_factors, 'risk_breakdown.png')
    visualizer.plot_vegetation_indices(indices, 'vegetation_indices.png')
    
    print("Visualizations generated successfully!")